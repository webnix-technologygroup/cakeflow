"""add order payment fields"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

payment_method = postgresql.ENUM("CASH", "CARD", name="paymentmethod", create_type=False)


def upgrade():
    bind = op.get_bind()
    existing = {column["name"] for column in sa.inspect(bind).get_columns("orders")}
    postgresql.ENUM("CASH", "CARD", name="paymentmethod").create(bind, checkfirst=True)
    if "payment_method" not in existing:
        op.add_column("orders", sa.Column("payment_method", payment_method, nullable=False, server_default="CASH"))
    if "prepayment_amount" not in existing:
        op.add_column("orders", sa.Column("prepayment_amount", sa.Numeric(12, 2), nullable=False, server_default="0"))
    if "payment_claimed_at" not in existing:
        op.add_column("orders", sa.Column("payment_claimed_at", sa.DateTime(timezone=True), nullable=True))
    if "payment_confirmed_at" not in existing:
        op.add_column("orders", sa.Column("payment_confirmed_at", sa.DateTime(timezone=True), nullable=True))
    op.execute("UPDATE orders SET prepayment_amount = ROUND(calculated_price * 0.30, 2) WHERE prepayment_amount = 0")
    op.alter_column("orders", "payment_method", server_default=None)
    op.alter_column("orders", "prepayment_amount", server_default=None)


def downgrade():
    bind = op.get_bind()
    existing = {column["name"] for column in sa.inspect(bind).get_columns("orders")}
    for column in ("payment_confirmed_at", "payment_claimed_at", "prepayment_amount", "payment_method"):
        if column in existing:
            op.drop_column("orders", column)
    postgresql.ENUM("CASH", "CARD", name="paymentmethod").drop(bind, checkfirst=True)
