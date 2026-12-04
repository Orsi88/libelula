"""initial schema: every table of docs/data-model.md

Revision ID: 0001
Revises:
Create Date: 2026-11-24
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('app_user',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('email', sa.Text(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('password_hash', sa.Text(), nullable=False),
    sa.Column('must_change_password', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('is_admin', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('status', sa.Text(), server_default='ACTIVE', nullable=False),
    sa.Column('failed_login_count', sa.Integer(), server_default='0', nullable=False),
    sa.Column('locked_until', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name=op.f('ck_app_user_status')),
    sa.CheckConstraint('email = lower(email)', name=op.f('ck_app_user_email_lowercase')),
    sa.CheckConstraint('failed_login_count >= 0', name=op.f('ck_app_user_failed_login_count')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_app_user')),
    sa.UniqueConstraint('email', name=op.f('uq_app_user_email'))
    )
    op.create_table('model',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('task', sa.Text(), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_model')),
    sa.UniqueConstraint('name', name=op.f('uq_model_name'))
    )
    op.create_table('organization',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('status', sa.Text(), server_default='ACTIVE', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name=op.f('ck_organization_status')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_organization'))
    )
    op.create_table('device',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('organization_id', sa.UUID(), nullable=False),
    sa.Column('code', sa.Text(), nullable=False),
    sa.Column('name', sa.Text(), nullable=True),
    sa.Column('type', sa.Text(), nullable=False),
    sa.Column('registration_status', sa.Text(), server_default='ACTIVE', nullable=False),
    sa.Column('operational_status', sa.Text(), server_default='OPERATIONAL', nullable=False),
    sa.Column('credential_hash', sa.Text(), nullable=True),
    sa.Column('credential_issued_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('credential_revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_seen_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("operational_status IN ('OPERATIONAL', 'MAINTENANCE', 'UNAVAILABLE')", name=op.f('ck_device_operational_status')),
    sa.CheckConstraint("registration_status IN ('ACTIVE', 'INACTIVE')", name=op.f('ck_device_registration_status')),
    sa.CheckConstraint("type IN ('HELMET_CAMERA', 'MOBILE_TEST')", name=op.f('ck_device_type')),
    sa.ForeignKeyConstraint(['organization_id'], ['organization.id'], name=op.f('fk_device_organization_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_device')),
    sa.UniqueConstraint('organization_id', 'code', name=op.f('uq_device_organization_id_code')),
    sa.UniqueConstraint('organization_id', 'id', name=op.f('uq_device_organization_id_id'))
    )
    op.create_table('model_version',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('model_id', sa.UUID(), nullable=False),
    sa.Column('version_label', sa.Text(), nullable=False),
    sa.Column('variant', sa.Text(), nullable=False),
    sa.Column('labels', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('positive_label', sa.Text(), nullable=False),
    sa.Column('threshold', sa.Numeric(precision=4, scale=3), nullable=False),
    sa.Column('weights_key', sa.Text(), nullable=False),
    sa.Column('metrics', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('training_metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('activated_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('registered_by', sa.UUID(), nullable=False),
    sa.Column('registered_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('NOT is_active OR activated_at IS NOT NULL', name=op.f('ck_model_version_activated_when_active')),
    sa.CheckConstraint('threshold > 0 AND threshold < 1', name=op.f('ck_model_version_threshold_range')),
    sa.ForeignKeyConstraint(['model_id'], ['model.id'], name=op.f('fk_model_version_model_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['registered_by'], ['app_user.id'], name=op.f('fk_model_version_registered_by'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_model_version')),
    sa.UniqueConstraint('model_id', 'version_label', name=op.f('uq_model_version_model_id_version_label'))
    )
    op.create_table('organization_membership',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('organization_id', sa.UUID(), nullable=False),
    sa.Column('user_id', sa.UUID(), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('started_by', sa.UUID(), nullable=False),
    sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('ended_by', sa.UUID(), nullable=True),
    sa.CheckConstraint('ended_at IS NULL OR ended_at >= started_at', name=op.f('ck_organization_membership_ended_after_started')),
    sa.ForeignKeyConstraint(['ended_by'], ['app_user.id'], name=op.f('fk_organization_membership_ended_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['organization_id'], ['organization.id'], name=op.f('fk_organization_membership_organization_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['started_by'], ['app_user.id'], name=op.f('fk_organization_membership_started_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['user_id'], ['app_user.id'], name=op.f('fk_organization_membership_user_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_organization_membership'))
    )
    op.create_table('password_reset_token',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('user_id', sa.UUID(), nullable=False),
    sa.Column('token_hash', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('used_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint('expires_at > created_at', name=op.f('ck_password_reset_token_expires_after_creation')),
    sa.ForeignKeyConstraint(['user_id'], ['app_user.id'], name=op.f('fk_password_reset_token_user_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_password_reset_token')),
    sa.UniqueConstraint('token_hash', name=op.f('uq_password_reset_token_token_hash'))
    )
    op.create_table('project',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('organization_id', sa.UUID(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('timezone', sa.Text(), nullable=False),
    sa.Column('status', sa.Text(), server_default='ACTIVE', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.UUID(), nullable=False),
    sa.Column('status_changed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('ACTIVE', 'ARCHIVED', 'COMPLETED', 'CANCELLED')", name=op.f('ck_project_status')),
    sa.ForeignKeyConstraint(['created_by'], ['app_user.id'], name=op.f('fk_project_created_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['organization_id'], ['organization.id'], name=op.f('fk_project_organization_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_project')),
    sa.UniqueConstraint('organization_id', 'id', name=op.f('uq_project_organization_id_id'))
    )
    op.create_table('user_session',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('user_id', sa.UUID(), nullable=False),
    sa.Column('refresh_token_hash', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint('expires_at > created_at', name=op.f('ck_user_session_expires_after_creation')),
    sa.ForeignKeyConstraint(['user_id'], ['app_user.id'], name=op.f('fk_user_session_user_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_user_session')),
    sa.UniqueConstraint('refresh_token_hash', name=op.f('uq_user_session_refresh_token_hash'))
    )
    op.create_table('audit_event',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('occurred_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('actor_type', sa.Text(), nullable=False),
    sa.Column('actor_user_id', sa.UUID(), nullable=True),
    sa.Column('actor_device_id', sa.UUID(), nullable=True),
    sa.Column('organization_id', sa.UUID(), nullable=True),
    sa.Column('project_id', sa.UUID(), nullable=True),
    sa.Column('action', sa.Text(), nullable=False),
    sa.Column('entity_type', sa.Text(), nullable=False),
    sa.Column('entity_id', sa.UUID(), nullable=False),
    sa.Column('before', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('after', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.CheckConstraint("(actor_type = 'USER' AND actor_user_id IS NOT NULL AND actor_device_id IS NULL) OR (actor_type = 'DEVICE' AND actor_device_id IS NOT NULL AND actor_user_id IS NULL) OR (actor_type = 'SYSTEM' AND actor_user_id IS NULL AND actor_device_id IS NULL)", name=op.f('ck_audit_event_actor_matches_type')),
    sa.CheckConstraint("actor_type IN ('USER', 'DEVICE', 'SYSTEM')", name=op.f('ck_audit_event_actor_type')),
    sa.ForeignKeyConstraint(['actor_device_id'], ['device.id'], name=op.f('fk_audit_event_actor_device_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['actor_user_id'], ['app_user.id'], name=op.f('fk_audit_event_actor_user_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['organization_id'], ['organization.id'], name=op.f('fk_audit_event_organization_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['project_id'], ['project.id'], name=op.f('fk_audit_event_project_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_audit_event'))
    )
    op.create_table('collection_config_version',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('project_id', sa.UUID(), nullable=False),
    sa.Column('days_of_week', postgresql.ARRAY(sa.SmallInteger()), nullable=False),
    sa.Column('window_start', sa.Time(), nullable=False),
    sa.Column('window_end', sa.Time(), nullable=False),
    sa.Column('interval_seconds', sa.Integer(), nullable=False),
    sa.Column('valid_from', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('valid_to', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_by', sa.UUID(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('cardinality(days_of_week) > 0 AND days_of_week <@ ARRAY[1,2,3,4,5,6,7]::smallint[]', name=op.f('ck_collection_config_version_days_of_week')),
    sa.CheckConstraint('interval_seconds IN (10, 30, 60, 300, 600, 1800)', name=op.f('ck_collection_config_version_interval_seconds')),
    sa.CheckConstraint('valid_to IS NULL OR valid_to > valid_from', name=op.f('ck_collection_config_version_valid_range')),
    sa.CheckConstraint('window_start < window_end', name=op.f('ck_collection_config_version_window_same_day')),
    sa.ForeignKeyConstraint(['created_by'], ['app_user.id'], name=op.f('fk_collection_config_version_created_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['project_id'], ['project.id'], name=op.f('fk_collection_config_version_project_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_collection_config_version'))
    )
    op.create_table('device_allocation',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('organization_id', sa.UUID(), nullable=False),
    sa.Column('device_id', sa.UUID(), nullable=False),
    sa.Column('project_id', sa.UUID(), nullable=False),
    sa.Column('follow_project_collection_config', sa.Boolean(), nullable=False),
    sa.Column('allocated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('allocated_by', sa.UUID(), nullable=False),
    sa.Column('deallocated_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('deallocated_by', sa.UUID(), nullable=True),
    sa.Column('end_reason', sa.Text(), nullable=True),
    sa.CheckConstraint("end_reason IN ('RELEASED', 'TRANSFERRED', 'DEVICE_INACTIVATED', 'PROJECT_CLOSED')", name=op.f('ck_device_allocation_end_reason')),
    sa.CheckConstraint('(deallocated_at IS NULL) = (end_reason IS NULL)', name=op.f('ck_device_allocation_end_reason_when_closed')),
    sa.CheckConstraint('deallocated_at IS NULL OR deallocated_at >= allocated_at', name=op.f('ck_device_allocation_ended_after_started')),
    sa.ForeignKeyConstraint(['allocated_by'], ['app_user.id'], name=op.f('fk_device_allocation_allocated_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['deallocated_by'], ['app_user.id'], name=op.f('fk_device_allocation_deallocated_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['organization_id', 'device_id'], ['device.organization_id', 'device.id'], name=op.f('fk_device_allocation_organization_id_device_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['organization_id', 'project_id'], ['project.organization_id', 'project.id'], name=op.f('fk_device_allocation_organization_id_project_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['organization_id'], ['organization.id'], name=op.f('fk_device_allocation_organization_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_device_allocation')),
    sa.UniqueConstraint('id', 'device_id', 'project_id', name=op.f('uq_device_allocation_id_device_id_project_id'))
    )
    op.create_table('project_member',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('project_id', sa.UUID(), nullable=False),
    sa.Column('user_id', sa.UUID(), nullable=False),
    sa.Column('role', sa.Text(), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('started_by', sa.UUID(), nullable=False),
    sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('ended_by', sa.UUID(), nullable=True),
    sa.CheckConstraint("role IN ('RESPONSAVEL', 'VISUALIZADOR')", name=op.f('ck_project_member_role')),
    sa.CheckConstraint('ended_at IS NULL OR ended_at >= started_at', name=op.f('ck_project_member_ended_after_started')),
    sa.ForeignKeyConstraint(['ended_by'], ['app_user.id'], name=op.f('fk_project_member_ended_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['project_id'], ['project.id'], name=op.f('fk_project_member_project_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['started_by'], ['app_user.id'], name=op.f('fk_project_member_started_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['user_id'], ['app_user.id'], name=op.f('fk_project_member_user_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_project_member'))
    )
    op.create_table('report_emission',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('code', sa.Text(), nullable=False),
    sa.Column('project_id', sa.UUID(), nullable=False),
    sa.Column('scope', sa.Text(), nullable=False),
    sa.Column('period_start', sa.Date(), nullable=True),
    sa.Column('period_end', sa.Date(), nullable=True),
    sa.Column('issued_by', sa.UUID(), nullable=False),
    sa.Column('issued_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(scope = 'FULL' AND period_start IS NULL AND period_end IS NULL) OR (scope = 'PERIOD' AND period_start IS NOT NULL AND period_end IS NOT NULL AND period_start <= period_end)", name=op.f('ck_report_emission_period_matches_scope')),
    sa.CheckConstraint("code ~ '^REL-[0-9]{4}-[0-9]{6}$'", name=op.f('ck_report_emission_code_format')),
    sa.CheckConstraint("scope IN ('FULL', 'PERIOD')", name=op.f('ck_report_emission_scope')),
    sa.ForeignKeyConstraint(['issued_by'], ['app_user.id'], name=op.f('fk_report_emission_issued_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['project_id'], ['project.id'], name=op.f('fk_report_emission_project_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_report_emission')),
    sa.UniqueConstraint('code', name=op.f('uq_report_emission_code'))
    )
    op.create_table('image',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('organization_id', sa.UUID(), nullable=False),
    sa.Column('project_id', sa.UUID(), nullable=False),
    sa.Column('origin', sa.Text(), nullable=False),
    sa.Column('device_id', sa.UUID(), nullable=True),
    sa.Column('allocation_id', sa.UUID(), nullable=True),
    sa.Column('captured_by', sa.UUID(), nullable=True),
    sa.Column('uploaded_by', sa.UUID(), nullable=True),
    sa.Column('captured_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('received_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('processed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('latitude', sa.Numeric(precision=9, scale=6), nullable=True),
    sa.Column('longitude', sa.Numeric(precision=9, scale=6), nullable=True),
    sa.Column('location_accuracy_m', sa.Numeric(), nullable=True),
    sa.Column('exif_metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('sha256', sa.CHAR(length=64), nullable=False),
    sa.Column('mime_type', sa.Text(), nullable=False),
    sa.Column('size_bytes', sa.BigInteger(), nullable=False),
    sa.Column('original_filename', sa.Text(), nullable=True),
    sa.Column('storage_key', sa.Text(), nullable=True),
    sa.Column('storage_status', sa.Text(), server_default='TEMPORARY', nullable=False),
    sa.Column('processing_status', sa.Text(), server_default='RECEIVED', nullable=False),
    sa.CheckConstraint("(origin = 'AUTOMATIC_DEVICE' AND device_id IS NOT NULL AND allocation_id IS NOT NULL AND captured_by IS NULL AND uploaded_by IS NULL) OR (origin = 'APP_CAPTURE' AND device_id IS NULL AND allocation_id IS NULL AND captured_by IS NOT NULL AND uploaded_by IS NULL) OR (origin = 'UPLOAD' AND device_id IS NULL AND allocation_id IS NULL AND uploaded_by IS NOT NULL AND captured_by IS NULL)", name=op.f('ck_image_origin_context')),
    sa.CheckConstraint("(storage_key IS NULL) = (storage_status = 'DELETED')", name=op.f('ck_image_storage_key_unless_deleted')),
    sa.CheckConstraint("mime_type IN ('image/jpeg', 'image/png')", name=op.f('ck_image_mime_type')),
    sa.CheckConstraint("origin IN ('AUTOMATIC_DEVICE', 'APP_CAPTURE', 'UPLOAD')", name=op.f('ck_image_origin')),
    sa.CheckConstraint("processing_status IN ('RECEIVED', 'QUEUED', 'PROCESSING', 'PROCESSED', 'FAILED')", name=op.f('ck_image_processing_status')),
    sa.CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name=op.f('ck_image_sha256_hex')),
    sa.CheckConstraint("storage_status IN ('TEMPORARY', 'PERMANENT', 'DELETED')", name=op.f('ck_image_storage_status')),
    sa.CheckConstraint('(latitude IS NULL) = (longitude IS NULL)', name=op.f('ck_image_location_pair')),
    sa.CheckConstraint('latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180', name=op.f('ck_image_location_range')),
    sa.CheckConstraint('size_bytes > 0', name=op.f('ck_image_size_positive')),
    sa.ForeignKeyConstraint(['allocation_id', 'device_id', 'project_id'], ['device_allocation.id', 'device_allocation.device_id', 'device_allocation.project_id'], name=op.f('fk_image_allocation_id_device_id_project_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['captured_by'], ['app_user.id'], name=op.f('fk_image_captured_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['device_id'], ['device.id'], name=op.f('fk_image_device_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['organization_id', 'project_id'], ['project.organization_id', 'project.id'], name=op.f('fk_image_organization_id_project_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['organization_id'], ['organization.id'], name=op.f('fk_image_organization_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['uploaded_by'], ['app_user.id'], name=op.f('fk_image_uploaded_by'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_image')),
    sa.UniqueConstraint('id', 'project_id', name=op.f('uq_image_id_project_id')),
    sa.UniqueConstraint('project_id', 'sha256', name=op.f('uq_image_project_id_sha256'))
    )
    op.create_table('analysis',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('image_id', sa.UUID(), nullable=False),
    sa.Column('model_version_id', sa.UUID(), nullable=False),
    sa.Column('status', sa.Text(), server_default='QUEUED', nullable=False),
    sa.Column('requested_by', sa.UUID(), nullable=True),
    sa.Column('requested_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('predicted_label', sa.Text(), nullable=True),
    sa.Column('confidence', sa.Numeric(precision=5, scale=4), nullable=True),
    sa.Column('scores', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('is_possible_anomaly', sa.Boolean(), nullable=True),
    sa.Column('error_message', sa.Text(), nullable=True),
    sa.CheckConstraint("status <> 'FAILED' OR finished_at IS NOT NULL", name=op.f('ck_analysis_finished_when_failed')),
    sa.CheckConstraint("status <> 'SUCCEEDED' OR (finished_at IS NOT NULL AND predicted_label IS NOT NULL AND confidence IS NOT NULL AND is_possible_anomaly IS NOT NULL)", name=op.f('ck_analysis_result_when_succeeded')),
    sa.CheckConstraint("status IN ('QUEUED', 'RUNNING', 'SUCCEEDED', 'FAILED')", name=op.f('ck_analysis_status')),
    sa.CheckConstraint('confidence BETWEEN 0 AND 1', name=op.f('ck_analysis_confidence_range')),
    sa.ForeignKeyConstraint(['image_id'], ['image.id'], name=op.f('fk_analysis_image_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['model_version_id'], ['model_version.id'], name=op.f('fk_analysis_model_version_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['requested_by'], ['app_user.id'], name=op.f('fk_analysis_requested_by'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_analysis')),
    sa.UniqueConstraint('id', 'image_id', name=op.f('uq_analysis_id_image_id'))
    )
    op.create_table('occurrence',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('project_id', sa.UUID(), nullable=False),
    sa.Column('image_id', sa.UUID(), nullable=False),
    sa.Column('origin_analysis_id', sa.UUID(), nullable=False),
    sa.Column('status', sa.Text(), server_default='AWAITING_REVIEW', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('AWAITING_REVIEW', 'CONFIRMED', 'DISCARDED', 'REVIEWED_CONFIRMED', 'REVIEWED_DISCARDED')", name=op.f('ck_occurrence_status')),
    sa.ForeignKeyConstraint(['image_id', 'project_id'], ['image.id', 'image.project_id'], name=op.f('fk_occurrence_image_id_project_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['origin_analysis_id', 'image_id'], ['analysis.id', 'analysis.image_id'], name=op.f('fk_occurrence_origin_analysis_id_image_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['project_id'], ['project.id'], name=op.f('fk_occurrence_project_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_occurrence')),
    sa.UniqueConstraint('image_id', name=op.f('uq_occurrence_image_id')),
    sa.UniqueConstraint('origin_analysis_id', name=op.f('uq_occurrence_origin_analysis_id'))
    )
    op.create_table('occurrence_review',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('occurrence_id', sa.UUID(), nullable=False),
    sa.Column('sequence', sa.Integer(), nullable=False),
    sa.Column('decision', sa.Text(), nullable=False),
    sa.Column('justification', sa.Text(), nullable=True),
    sa.Column('reviewed_by', sa.UUID(), nullable=False),
    sa.Column('reviewed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("decision IN ('CONFIRMED', 'DISCARDED')", name=op.f('ck_occurrence_review_decision')),
    sa.CheckConstraint('sequence = 1 OR length(trim(justification)) > 0', name=op.f('ck_occurrence_review_justification_on_correction')),
    sa.CheckConstraint('sequence >= 1', name=op.f('ck_occurrence_review_sequence_positive')),
    sa.ForeignKeyConstraint(['occurrence_id'], ['occurrence.id'], name=op.f('fk_occurrence_review_occurrence_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['reviewed_by'], ['app_user.id'], name=op.f('fk_occurrence_review_reviewed_by'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_occurrence_review')),
    sa.UniqueConstraint('occurrence_id', 'sequence', name=op.f('uq_occurrence_review_occurrence_id_sequence'))
    )
    op.create_index('uq_model_version_single_active', 'model_version', ['is_active'], unique=True, postgresql_where=sa.text('is_active'))
    op.create_index('uq_organization_membership_current', 'organization_membership', ['organization_id', 'user_id'], unique=True, postgresql_where=sa.text('ended_at IS NULL'))
    op.create_index('uq_collection_config_version_current', 'collection_config_version', ['project_id'], unique=True, postgresql_where=sa.text('valid_to IS NULL'))
    op.create_index('uq_device_allocation_active', 'device_allocation', ['device_id'], unique=True, postgresql_where=sa.text('deallocated_at IS NULL'))
    op.create_index('uq_project_member_current', 'project_member', ['project_id', 'user_id'], unique=True, postgresql_where=sa.text('ended_at IS NULL'))
    

def downgrade() -> None:
    op.drop_table('occurrence_review')
    op.drop_table('occurrence')
    op.drop_table('analysis')
    op.drop_table('image')
    op.drop_table('report_emission')
    op.drop_table('project_member')
    op.drop_table('device_allocation')
    op.drop_table('collection_config_version')
    op.drop_table('audit_event')
    op.drop_table('user_session')
    op.drop_table('project')
    op.drop_table('password_reset_token')
    op.drop_table('organization_membership')
    op.drop_table('model_version')
    op.drop_table('device')
    op.drop_table('organization')
    op.drop_table('model')
    op.drop_table('app_user')
    