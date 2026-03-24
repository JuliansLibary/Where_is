"""Initial schema: all tables + pgvector extension

Revision ID: 001
Revises:
Create Date: 2024-01-01 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import UUID, JSONB

# revision identifiers
revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── pgvector extension ────────────────────────────────────────────────────
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # ── categories ────────────────────────────────────────────────────────────
    op.create_table(
        "categories",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("icon", sa.String(50), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_categories_name", "categories", ["name"])

    # ── cameras ───────────────────────────────────────────────────────────────
    op.create_table(
        "cameras",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("rtsp_url", sa.String(500), nullable=True),
        sa.Column("room_name", sa.String(100), nullable=True),
        sa.Column("calibration_params", JSONB, nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cameras_is_active", "cameras", ["is_active"])
    op.create_index("ix_cameras_room_name", "cameras", ["room_name"])

    # ── objects ───────────────────────────────────────────────────────────────
    op.create_table(
        "objects",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_name", sa.String(255), nullable=True),
        sa.Column("auto_label", sa.String(100), nullable=True),
        sa.Column(
            "category_id",
            sa.Integer(),
            sa.ForeignKey("categories.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("track_id", sa.String(100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_objects_user_name", "objects", ["user_name"])
    op.create_index("ix_objects_auto_label", "objects", ["auto_label"])
    op.create_index("ix_objects_category_id", "objects", ["category_id"])
    op.create_index("ix_objects_is_active", "objects", ["is_active"])

    # Trigger to auto-update updated_at on row change
    op.execute(
        """
        CREATE OR REPLACE FUNCTION update_updated_at_column()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = NOW();
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_objects_updated_at
        BEFORE UPDATE ON objects
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
        """
    )

    # ── object_embeddings ─────────────────────────────────────────────────────
    op.create_table(
        "object_embeddings",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "object_id",
            UUID(as_uuid=True),
            sa.ForeignKey("objects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("embedding", Vector(512), nullable=False),
        sa.Column(
            "source_type",
            sa.Enum(
                "auto_detection",
                "user_example",
                name="embedding_source_type",
            ),
            nullable=False,
            server_default="auto_detection",
        ),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_object_embeddings_object_id", "object_embeddings", ["object_id"])
    op.create_index("ix_object_embeddings_is_primary", "object_embeddings", ["is_primary"])

    # IVFFlat index for fast approximate cosine similarity search
    op.execute(
        """
        CREATE INDEX ix_object_embeddings_embedding_cosine
        ON object_embeddings
        USING ivfflat (embedding vector_cosine_ops)
        WITH (lists = 100);
        """
    )

    # ── object_observations ───────────────────────────────────────────────────
    op.create_table(
        "object_observations",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "object_id",
            UUID(as_uuid=True),
            sa.ForeignKey("objects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("position_x", sa.Float(), nullable=True),
        sa.Column("position_y", sa.Float(), nullable=True),
        sa.Column("bbox_x", sa.Float(), nullable=True),
        sa.Column("bbox_y", sa.Float(), nullable=True),
        sa.Column("bbox_w", sa.Float(), nullable=True),
        sa.Column("bbox_h", sa.Float(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column(
            "camera_id",
            UUID(as_uuid=True),
            sa.ForeignKey("cameras.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("snapshot_path", sa.String(500), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_object_observations_object_id", "object_observations", ["object_id"])
    op.create_index("ix_object_observations_timestamp", "object_observations", ["timestamp"])
    op.create_index("ix_object_observations_camera_id", "object_observations", ["camera_id"])

    # Composite index for the "is_currently_visible" query pattern
    op.create_index(
        "ix_object_observations_object_id_timestamp",
        "object_observations",
        ["object_id", "timestamp"],
    )

    # ── voice_command_logs ────────────────────────────────────────────────────
    op.create_table(
        "voice_command_logs",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("intent", sa.String(100), nullable=True),
        sa.Column("slots", JSONB, nullable=True),
        sa.Column("response_text", sa.Text(), nullable=True),
        sa.Column("success", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("processing_time_ms", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_voice_command_logs_timestamp", "voice_command_logs", ["timestamp"])
    op.create_index("ix_voice_command_logs_intent", "voice_command_logs", ["intent"])


def downgrade() -> None:
    op.drop_table("voice_command_logs")
    op.drop_index("ix_object_observations_object_id_timestamp", "object_observations")
    op.drop_index("ix_object_observations_camera_id", "object_observations")
    op.drop_index("ix_object_observations_timestamp", "object_observations")
    op.drop_index("ix_object_observations_object_id", "object_observations")
    op.drop_table("object_observations")
    op.drop_index("ix_object_embeddings_embedding_cosine", "object_embeddings")
    op.drop_index("ix_object_embeddings_is_primary", "object_embeddings")
    op.drop_index("ix_object_embeddings_object_id", "object_embeddings")
    op.drop_table("object_embeddings")
    op.execute("DROP TYPE IF EXISTS embedding_source_type")
    op.execute("DROP TRIGGER IF EXISTS trg_objects_updated_at ON objects")
    op.execute("DROP FUNCTION IF EXISTS update_updated_at_column()")
    op.drop_index("ix_objects_is_active", "objects")
    op.drop_index("ix_objects_category_id", "objects")
    op.drop_index("ix_objects_auto_label", "objects")
    op.drop_index("ix_objects_user_name", "objects")
    op.drop_table("objects")
    op.drop_index("ix_cameras_room_name", "cameras")
    op.drop_index("ix_cameras_is_active", "cameras")
    op.drop_table("cameras")
    op.drop_index("ix_categories_name", "categories")
    op.drop_table("categories")
    op.execute("DROP EXTENSION IF EXISTS vector")
