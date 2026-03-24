"""
IoU-based multi-object tracker (ByteTrack-style) for the Where_is pipeline.

ByteTrack associates high-confidence detections first (Hungarian algorithm on
IoU cost), then re-associates low-confidence detections with unmatched tracks
before finally initialising new tracks.

This implementation uses scipy.optimize.linear_sum_assignment (Hungarian) and
does not depend on any external ByteTrack package, making it portable.  The
``ultralytics`` built-in tracker is available but requires a YAML config path;
this self-contained version is easier to embed in a daemon process.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np
from loguru import logger
from scipy.optimize import linear_sum_assignment

from .detector import Detection


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class TrackedObject:
    """A detection that has been assigned a persistent track ID."""

    track_id: int
    class_name: str
    confidence: float
    frame_w: int
    frame_h: int

    # Normalised bbox (cx, cy, w, h)
    bbox_norm: tuple[float, float, float, float]

    # Absolute pixel bbox (x1, y1, x2, y2)
    bbox_pixels: tuple[int, int, int, int]

    # How many frames this track has existed
    age: int = 0

    # True only on the frame this track was first created
    is_new: bool = True

    # Consecutive frames without a matching detection
    disappeared: int = 0

    @property
    def center_norm(self) -> tuple[float, float]:
        cx, cy, _, _ = self.bbox_norm
        return cx, cy


# ---------------------------------------------------------------------------
# IoU helpers
# ---------------------------------------------------------------------------

def _iou(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> float:
    """Intersection-over-Union of two (x1,y1,x2,y2) boxes."""
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b

    inter_x1 = max(ax1, bx1)
    inter_y1 = max(ay1, by1)
    inter_x2 = min(ax2, bx2)
    inter_y2 = min(ay2, by2)

    inter_w = max(0, inter_x2 - inter_x1)
    inter_h = max(0, inter_y2 - inter_y1)
    inter_area = inter_w * inter_h

    area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
    area_b = max(0, bx2 - bx1) * max(0, by2 - by1)

    union = area_a + area_b - inter_area
    if union <= 0:
        return 0.0
    return inter_area / union


def _iou_matrix(
    tracks: list[TrackedObject],
    detections: list[Detection],
) -> np.ndarray:
    """Return an (N_tracks, N_detections) IoU cost matrix (1 - IoU)."""
    cost = np.ones((len(tracks), len(detections)), dtype=np.float64)
    for i, t in enumerate(tracks):
        for j, d in enumerate(detections):
            cost[i, j] = 1.0 - _iou(t.bbox_pixels, d.bbox_pixels)
    return cost


def _hungarian_match(
    cost: np.ndarray,
    iou_threshold: float = 0.3,
) -> tuple[list[tuple[int, int]], list[int], list[int]]:
    """
    Run the Hungarian algorithm on *cost*, then filter matches whose IoU
    is below *iou_threshold*.

    Returns
    -------
    matches       : list of (track_idx, det_idx)
    unmatched_trk : track indices with no acceptable match
    unmatched_det : detection indices with no acceptable match
    """
    if cost.size == 0:
        return [], list(range(cost.shape[0])), list(range(cost.shape[1]))

    row_ind, col_ind = linear_sum_assignment(cost)

    matches: list[tuple[int, int]] = []
    matched_trk: set[int] = set()
    matched_det: set[int] = set()

    for r, c in zip(row_ind, col_ind):
        iou_val = 1.0 - cost[r, c]
        if iou_val >= iou_threshold:
            matches.append((r, c))
            matched_trk.add(r)
            matched_det.add(c)

    unmatched_trk = [i for i in range(cost.shape[0]) if i not in matched_trk]
    unmatched_det = [j for j in range(cost.shape[1]) if j not in matched_det]
    return matches, unmatched_trk, unmatched_det


# ---------------------------------------------------------------------------
# Tracker
# ---------------------------------------------------------------------------

# High / low confidence split (mimics ByteTrack heuristic)
_HIGH_CONF_THRESHOLD: float = 0.6
_HIGH_IOU_THRESHOLD: float = 0.3
_LOW_IOU_THRESHOLD: float = 0.2


class ObjectTracker:
    """
    ByteTrack-style IoU tracker.

    Two-stage association:
    1. High-confidence detections are matched to active tracks using a
       relatively strict IoU gate.
    2. Remaining low-confidence detections are matched to *unmatched* tracks
       from stage 1 with a relaxed IoU gate.
    3. Any still-unmatched tracks have their ``disappeared`` counter
       incremented; tracks exceeding ``max_disappeared`` are removed.
    4. Unmatched detections spawn new tracks.
    """

    def __init__(self, max_disappeared: int = 30) -> None:
        self._max_disappeared = max_disappeared
        self._tracks: dict[int, TrackedObject] = {}
        self._next_id: int = 1

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def update(
        self,
        detections: list[Detection],
        frame: Optional[np.ndarray] = None,  # kept for API symmetry
    ) -> list[TrackedObject]:
        """
        Associate *detections* with existing tracks and return the updated
        list of active :class:`TrackedObject` instances.
        """
        active_tracks = list(self._tracks.values())

        if not detections:
            # No detections this frame – age all tracks
            for t in active_tracks:
                t.disappeared += 1
                t.is_new = False
                t.age += 1
            self._prune_lost()
            return list(self._tracks.values())

        # --- Split detections by confidence ---
        high_dets = [d for d in detections if d.confidence >= _HIGH_CONF_THRESHOLD]
        low_dets = [d for d in detections if d.confidence < _HIGH_CONF_THRESHOLD]

        matched: list[tuple[int, int]] = []   # (track_id, det_idx_in_original)
        matched_track_ids: set[int] = set()
        matched_det_indices: set[int] = set()

        # ---- Stage 1: high-confidence detections vs all active tracks ----
        if active_tracks and high_dets:
            cost = _iou_matrix(active_tracks, high_dets)
            m, unm_trk, unm_det = _hungarian_match(cost, _HIGH_IOU_THRESHOLD)
            for ti, di in m:
                track_id = active_tracks[ti].track_id
                # di is index into high_dets; map back to original detections
                orig_idx = detections.index(high_dets[di])
                matched.append((track_id, orig_idx))
                matched_track_ids.add(track_id)
                matched_det_indices.add(orig_idx)
            unmatched_track_objs = [active_tracks[i] for i in unm_trk]
        else:
            unmatched_track_objs = list(active_tracks)

        # ---- Stage 2: low-confidence detections vs remaining tracks ----
        if unmatched_track_objs and low_dets:
            cost2 = _iou_matrix(unmatched_track_objs, low_dets)
            m2, _, unm_det2 = _hungarian_match(cost2, _LOW_IOU_THRESHOLD)
            for ti, di in m2:
                track_id = unmatched_track_objs[ti].track_id
                orig_idx = detections.index(low_dets[di])
                matched.append((track_id, orig_idx))
                matched_track_ids.add(track_id)
                matched_det_indices.add(orig_idx)

        # ---- Apply matched updates ----
        for track_id, det_idx in matched:
            det = detections[det_idx]
            t = self._tracks[track_id]
            t.bbox_norm = det.bbox_norm
            t.bbox_pixels = det.bbox_pixels
            t.confidence = det.confidence
            t.class_name = det.class_name
            t.frame_w = det.frame_w
            t.frame_h = det.frame_h
            t.disappeared = 0
            t.is_new = False
            t.age += 1

        # ---- Age unmatched tracks ----
        for t in active_tracks:
            if t.track_id not in matched_track_ids:
                t.disappeared += 1
                t.is_new = False
                t.age += 1

        # ---- Spawn new tracks for unmatched detections ----
        for idx, det in enumerate(detections):
            if idx not in matched_det_indices:
                new_track = TrackedObject(
                    track_id=self._next_id,
                    class_name=det.class_name,
                    confidence=det.confidence,
                    frame_w=det.frame_w,
                    frame_h=det.frame_h,
                    bbox_norm=det.bbox_norm,
                    bbox_pixels=det.bbox_pixels,
                    age=1,
                    is_new=True,
                    disappeared=0,
                )
                self._tracks[self._next_id] = new_track
                logger.debug(
                    "Tracker: new track #{} for class '{}' (conf={:.2f})",
                    self._next_id,
                    det.class_name,
                    det.confidence,
                )
                self._next_id += 1

        self._prune_lost()

        result = list(self._tracks.values())
        logger.debug(
            "Tracker: {} active tracks after update ({} detections in)",
            len(result),
            len(detections),
        )
        return result

    @property
    def track_count(self) -> int:
        return len(self._tracks)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _prune_lost(self) -> None:
        """Remove tracks that have been missing too long."""
        lost = [
            tid
            for tid, t in self._tracks.items()
            if t.disappeared > self._max_disappeared
        ]
        for tid in lost:
            logger.debug(
                "Tracker: track #{} removed after {} disappeared frames",
                tid,
                self._tracks[tid].disappeared,
            )
            del self._tracks[tid]
