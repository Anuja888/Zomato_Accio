"""Initial schema

Revision ID: 001
Revises:
Create Date: 2024-01-01 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # users
    op.create_table(
        'users',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('email', sa.String(255), nullable=False),
        sa.Column('hashed_password', sa.String(255), nullable=False),
        sa.Column('full_name', sa.String(255), nullable=False),
        sa.Column('role', sa.Enum('customer', 'restaurant', 'rider', 'admin', name='user_role'), nullable=False),
        sa.Column('is_active', sa.Boolean, nullable=False, default=True),
        sa.Column('phone', sa.String(20), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_users_email', 'users', ['email'], unique=True)

    # restaurants
    op.create_table(
        'restaurants',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('address', sa.String(500), nullable=True),
        sa.Column('lat', sa.Float, nullable=True),
        sa.Column('lng', sa.Float, nullable=True),
        sa.Column('is_active', sa.Boolean, nullable=False, default=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_restaurants_user_id', 'restaurants', ['user_id'], unique=True)

    # menu_items
    op.create_table(
        'menu_items',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('restaurant_id', sa.String(36), sa.ForeignKey('restaurants.id'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.String(1000), nullable=True),
        sa.Column('price', sa.Integer, nullable=False),
        sa.Column('available', sa.Boolean, nullable=False, default=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_menu_items_restaurant_id', 'menu_items', ['restaurant_id'])

    # riders
    op.create_table(
        'riders',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('capacity', sa.Integer, nullable=False, default=2),
        sa.Column('active_count', sa.Integer, nullable=False, default=0),
        sa.Column('reserved_count', sa.Integer, nullable=False, default=0),
        sa.Column('rating', sa.Float, nullable=False, default=0.0),
        sa.Column('rating_count', sa.Integer, nullable=False, default=0),
        sa.Column('total_deliveries', sa.Integer, nullable=False, default=0),
        sa.Column('total_online_seconds', sa.Integer, nullable=False, default=0),
        sa.Column('is_active', sa.Boolean, nullable=False, default=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_riders_user_id', 'riders', ['user_id'], unique=True)

    # orders
    op.create_table(
        'orders',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('customer_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('restaurant_id', sa.String(36), sa.ForeignKey('restaurants.id'), nullable=False),
        sa.Column('rider_id', sa.String(36), sa.ForeignKey('riders.id'), nullable=True),
        sa.Column('status', sa.Enum('PLACED', 'ACCEPTED', 'READY', 'PICKED_UP', 'DELIVERED', 'CANCELLED', name='order_status'), nullable=False, default='PLACED'),
        sa.Column('total', sa.Integer, nullable=False),
        sa.Column('delivery_lat', sa.Float, nullable=False),
        sa.Column('delivery_lng', sa.Float, nullable=False),
        sa.Column('is_paid', sa.Boolean, nullable=False, default=False),
        sa.Column('payment_event_id', sa.String(255), nullable=True),
        sa.Column('expected_ready_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('placed_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('accepted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('ready_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('picked_up_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('delivered_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cancelled_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cancel_reason', sa.String(500), nullable=True),
        sa.Column('is_batched', sa.Boolean, nullable=False, default=False),
        sa.Column('batch_id', sa.String(36), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_orders_customer_id', 'orders', ['customer_id'])
    op.create_index('ix_orders_restaurant_id', 'orders', ['restaurant_id'])
    op.create_index('ix_orders_rider_id', 'orders', ['rider_id'])
    op.create_index('ix_orders_status', 'orders', ['status'])

    # order_items
    op.create_table(
        'order_items',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('order_id', sa.String(36), sa.ForeignKey('orders.id'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('qty', sa.Integer, nullable=False),
        sa.Column('price', sa.Integer, nullable=False),
    )
    op.create_index('ix_order_items_order_id', 'order_items', ['order_id'])

    # order_timeline
    op.create_table(
        'order_timeline',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('order_id', sa.String(36), sa.ForeignKey('orders.id'), nullable=False),
        sa.Column('status', sa.String(50), nullable=False),
        sa.Column('actor_id', sa.String(36), nullable=True),
        sa.Column('actor_role', sa.String(50), nullable=True),
        sa.Column('note', sa.String(500), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_order_timeline_order_id', 'order_timeline', ['order_id'])

    # offers
    op.create_table(
        'offers',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('order_id', sa.String(36), sa.ForeignKey('orders.id'), nullable=False),
        sa.Column('rider_id', sa.String(36), sa.ForeignKey('riders.id'), nullable=False),
        sa.Column('status', sa.Enum('PENDING', 'ACCEPTED', 'DECLINED', 'EXPIRED', name='offer_status'), nullable=False, default='PENDING'),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('order_id', 'rider_id', name='uq_offer_order_rider'),
    )
    op.create_index('ix_offers_order_id', 'offers', ['order_id'])
    op.create_index('ix_offers_rider_id', 'offers', ['rider_id'])
    op.create_index('ix_offers_status', 'offers', ['status'])
    # Partial unique index: one PENDING offer per order
    op.execute(
        "CREATE UNIQUE INDEX uq_one_pending_offer_per_order ON offers(order_id) WHERE status = 'PENDING'"
    )

    # payment_events
    op.create_table(
        'payment_events',
        sa.Column('id', sa.String(255), primary_key=True),
        sa.Column('order_id', sa.String(36), sa.ForeignKey('orders.id'), nullable=False),
        sa.Column('event_type', sa.String(100), nullable=False),
        sa.Column('amount', sa.Integer, nullable=False),
        sa.Column('flagged_for_refund', sa.Boolean, nullable=False, default=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_payment_events_order_id', 'payment_events', ['order_id'])

    # idempotency_keys
    op.create_table(
        'idempotency_keys',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('customer_id', sa.String(36), nullable=False),
        sa.Column('key', sa.String(255), nullable=False),
        sa.Column('request_hash', sa.String(64), nullable=False),
        sa.Column('response_json', sa.Text, nullable=False),
        sa.Column('status_code', sa.Integer, nullable=False, default=200),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('customer_id', 'key', name='uq_idempotency_customer_key'),
    )
    op.create_index('ix_idempotency_keys_customer_id', 'idempotency_keys', ['customer_id'])

    # dispatch_jobs
    op.create_table(
        'dispatch_jobs',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('order_id', sa.String(36), sa.ForeignKey('orders.id'), nullable=False),
        sa.Column('status', sa.String(50), nullable=False, default='QUEUED'),
        sa.Column('attempt', sa.Integer, nullable=False, default=0),
        sa.Column('round', sa.Integer, nullable=False, default=0),
        sa.Column('last_reason', sa.String(255), nullable=True),
        sa.Column('next_retry_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_dispatch_jobs_order_id', 'dispatch_jobs', ['order_id'], unique=True)
    op.create_index('ix_dispatch_jobs_status', 'dispatch_jobs', ['status'])

    # ratings
    op.create_table(
        'ratings',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('order_id', sa.String(36), sa.ForeignKey('orders.id'), nullable=False),
        sa.Column('rider_id', sa.String(36), sa.ForeignKey('riders.id'), nullable=False),
        sa.Column('customer_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('score', sa.Integer, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('order_id', 'customer_id', name='uq_rating_order_customer'),
    )

    # system_settings
    op.create_table(
        'system_settings',
        sa.Column('key', sa.String(100), primary_key=True),
        sa.Column('value', sa.String(500), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('ratings')
    op.drop_table('system_settings')
    op.drop_table('dispatch_jobs')
    op.drop_table('idempotency_keys')
    op.drop_table('payment_events')
    op.drop_table('offers')
    op.drop_table('order_timeline')
    op.drop_table('order_items')
    op.drop_table('orders')
    op.drop_table('riders')
    op.drop_table('menu_items')
    op.drop_table('restaurants')
    op.drop_table('users')
    op.execute("DROP TYPE IF EXISTS user_role")
    op.execute("DROP TYPE IF EXISTS order_status")
    op.execute("DROP TYPE IF EXISTS offer_status")
