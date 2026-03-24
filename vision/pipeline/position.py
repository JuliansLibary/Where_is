"""
Homography-based position mapper for the Where_is vision pipeline.

Maps pixel coordinates (from the camera image) to real-world room coordinates
(in metres) using a 3x3 homography matrix.

If no calibration data is available the mapper falls back to returning
normalised image coordinates in the range [0, 1].
"""

from __future__ import annotations

from typing import Optional

import numpy as np
from loguru import logger


# ---------------------------------------------------------------------------
# PositionMapper
# ---------------------------------------------------------------------------

class PositionMapper:
    """
    Convert normalised/pixel bbox centres to room coordinates.

    Parameters
    ----------
    calibration_params:
        Optional dict with keys:
        - ``"homography_matrix"`` : 3x3 list-of-lists (image → room)
        - ``"room_width_m"``      : float
        - ``"room_height_m"``     : float

        When *None* the mapper returns normalised image coordinates
        (cx / frame_w, cy / frame_h).
    """

    def __init__(self, calibration_params: Optional[dict] = None) -> None:
        self._homography: Optional[np.ndarray] = None
        self._room_width: float = 1.0
        self._room_height: float = 1.0

        if calibration_params is not None:
            self._load_calibration(calibration_params)
        else:
            logger.info(
                "PositionMapper: no calibration – using normalised image coordinates"
            )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def map(
        self,
        bbox_center_x: float,
        bbox_center_y: float,
        frame_w: int,
        frame_h: int,
    ) -> tuple[float, float]:
        """
        Map a bounding-box centre (pixel space) to room coordinates.

        Parameters
        ----------
        bbox_center_x / bbox_center_y:
            Pixel coordinates of the bbox centre.
        frame_w / frame_h:
            Dimensions of the source frame.

        Returns
        -------
        (x_m, y_m) in metres if homography is available, or
        (x_norm, y_norm) ∈ [0, 1] otherwise.
        """
        if frame_w <= 0 or frame_h <= 0:
            return 0.0, 0.0

        if self._homography is None:
            # Normalised image coordinates
            return (
                float(np.clip(bbox_center_x / frame_w, 0.0, 1.0)),
                float(np.clip(bbox_center_y / frame_h, 0.0, 1.0)),
            )

        # Apply homography: project pixel point through H
        src_pt = np.array([[[bbox_center_x, bbox_center_y]]], dtype=np.float64)
        dst_pt = self._perspective_transform(src_pt, self._homography)
        x_m = float(np.clip(dst_pt[0, 0], 0.0, self._room_width))
        y_m = float(np.clip(dst_pt[0, 1], 0.0, self._room_height))
        return x_m, y_m

    def calibrate_from_points(
        self,
        image_points: list[tuple[float, float]],
        room_points: list[tuple[float, float]],
    ) -> dict:
        """
        Compute a homography matrix from corresponding point pairs and return
        the calibration dict (which can also be persisted to disk).

        Parameters
        ----------
        image_points:
            At least 4 (x, y) pixel coordinates in the camera image.
        room_points:
            Corresponding (x_m, y_m) real-world positions in the room.

        Returns
        -------
        calibration_params dict suitable for passing to the constructor.

        Raises
        ------
        ValueError
            If fewer than 4 point pairs are provided or OpenCV fails.
        """
        if len(image_points) < 4 or len(room_points) < 4:
            raise ValueError(
                "At least 4 corresponding point pairs are required for homography "
                f"estimation (got {len(image_points)})"
            )
        if len(image_points) != len(room_points):
            raise ValueError(
                "image_points and room_points must have the same length "
                f"({len(image_points)} vs {len(room_points)})"
            )

        import cv2  # local import to avoid mandatory dependency at module level

        src = np.array(image_points, dtype=np.float32)
        dst = np.array(room_points, dtype=np.float32)

        H, mask = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
        if H is None:
            raise ValueError("cv2.findHomography returned None – check input points")

        inlier_count = int(mask.sum()) if mask is not None else 0
        logger.info(
            "PositionMapper.calibrate_from_points(): homography computed "
            "({}/{} inliers)",
            inlier_count,
            len(image_points),
        )

        # Update self so the mapper is immediately usable after calibration
        self._homography = H.astype(np.float64)

        params: dict = {
            "homography_matrix": H.tolist(),
            "room_width_m": self._room_width,
            "room_height_m": self._room_height,
        }
        return params

    def update_room_dimensions(self, width_m: float, height_m: float) -> None:
        """Update the room dimensions used for clamping output coordinates."""
        if width_m <= 0 or height_m <= 0:
            raise ValueError("Room dimensions must be positive")
        self._room_width = width_m
        self._room_height = height_m

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _load_calibration(self, params: dict) -> None:
        """Parse and validate calibration dict, populating internal state."""
        try:
            H_raw = params["homography_matrix"]
            H = np.array(H_raw, dtype=np.float64)
            if H.shape != (3, 3):
                raise ValueError(
                    f"homography_matrix must be 3x3, got shape {H.shape}"
                )
            self._homography = H

            self._room_width = float(params.get("room_width_m", 1.0))
            self._room_height = float(params.get("room_height_m", 1.0))
            if self._room_width <= 0 or self._room_height <= 0:
                raise ValueError("room_width_m and room_height_m must be positive")

            logger.info(
                "PositionMapper: loaded homography, room {}m x {}m",
                self._room_width,
                self._room_height,
            )
        except KeyError as exc:
            logger.error(
                "PositionMapper: missing calibration key {}; "
                "falling back to normalised coords",
                exc,
            )
            self._homography = None
        except (ValueError, TypeError) as exc:
            logger.error(
                "PositionMapper: invalid calibration data ({}); "
                "falling back to normalised coords",
                exc,
            )
            self._homography = None

    @staticmethod
    def _perspective_transform(
        points: np.ndarray,
        H: np.ndarray,
    ) -> np.ndarray:
        """
        Apply a 3x3 homography to an array of shape (N, 1, 2).

        Returns an (N, 2) array of transformed points.
        """
        # Manual perspective division to avoid an OpenCV dependency here
        pts = points.reshape(-1, 2)
        ones = np.ones((pts.shape[0], 1), dtype=np.float64)
        pts_h = np.hstack([pts, ones])          # (N, 3)
        mapped = (H @ pts_h.T).T                # (N, 3)
        w = mapped[:, 2:3]
        # Guard against near-zero homogeneous coordinate
        w = np.where(np.abs(w) < 1e-10, 1e-10, w)
        return (mapped[:, :2] / w)              # (N, 2)
