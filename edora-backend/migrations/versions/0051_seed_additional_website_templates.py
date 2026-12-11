"""Add two professionally styled website template examples."""
from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa

revision = "0051"
down_revision = "0050"
branch_labels = None
depends_on = None


def upgrade():
    templates = sa.table(
        "website_templates",
        sa.column("id", sa.Integer),
        sa.column("name", sa.String),
        sa.column("description", sa.String),
        sa.column("layout", sa.JSON),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    connection = op.get_bind()
    existing_names = set(connection.execute(sa.select(templates.c.name)).scalars())
    timestamp = datetime.now(timezone.utc)
    examples = [
        {
            "name": "Cobalt Review",
            "description": "A composed navy-and-slate design with a right-hand navigation and clear reading space.",
            "layout": {
                "menu_position": "right",
                "show_downloads": True,
                "show_journal_info": True,
                "show_submissions": True,
                "sections": [
                    {"type": "header", "title": "Your website", "content": "A place for your ideas.", "background_color": "#203b56", "text_color": "#ffffff"},
                    {"type": "menu", "title": "Explore", "content": "Home\nAbout\nArticles\nContact\nDisclaimer", "background_color": "#e9eff4", "text_color": "#304b63"},
                    {"type": "content", "title": "Welcome to your website", "content": "Share your stories, showcase your work, and connect with your readers.", "background_color": "#ffffff", "text_color": "#293846"},
                    {"type": "footer", "title": "Stay connected", "content": "Your website. All rights reserved.", "background_color": "#dce6ed", "text_color": "#35536d"},
                ],
            },
        },
        {
            "name": "Terracotta Editorial",
            "description": "A warm ivory and terracotta palette with a familiar horizontal menu and editorial character.",
            "layout": {
                "menu_position": "top",
                "show_downloads": True,
                "show_journal_info": True,
                "show_submissions": True,
                "sections": [
                    {"type": "header", "title": "Your website", "content": "A place for your ideas.", "background_color": "#643b35", "text_color": "#ffffff"},
                    {"type": "menu", "title": "Explore", "content": "Home\nAbout\nArticles\nContact\nDisclaimer", "background_color": "#f2e9df", "text_color": "#5a463e"},
                    {"type": "content", "title": "Welcome to your website", "content": "Share your stories, showcase your work, and connect with your readers.", "background_color": "#fffdfa", "text_color": "#302b28"},
                    {"type": "footer", "title": "Stay connected", "content": "Your website. All rights reserved.", "background_color": "#e7d7c6", "text_color": "#5a463e"},
                ],
            },
        },
    ]
    new_templates = [
        {
            **example,
            "created_at": timestamp,
            "updated_at": timestamp,
        }
        for example in examples
        if example["name"] not in existing_names
    ]
    if new_templates:
        connection.execute(templates.insert(), new_templates)


def downgrade():
    # Keep seeded templates and any admin edits or account selections intact.
    pass
