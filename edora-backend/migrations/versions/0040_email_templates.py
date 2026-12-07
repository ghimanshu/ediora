"""Database email templates and journal-specific copies."""
from alembic import op
import sqlalchemy as sa
revision = "0040"
down_revision = "0039"
branch_labels = None
depends_on = None
SEEDS = [{'name': 'article_accepted',
  'subject': 'Article acceptance confirmation - ${journal_name}',
  'text': 'Dear ${author_name},\n'
          '\n'
          'We are pleased to confirm that your paper "${article_title}" has been accepted for publication in '
          '${journal_name}. Your official acceptance letter is attached.\n'
          '\n'
          'Your paper will be published after receipt and verification of the article publication charge: '
          '${apc_currency} ${apc_amount}.\n'
          '\n'
          'Bank details:\n'
          '${bank_details}\n'
          '\n'
          '${payment_instructions}\n'
          '\n'
          'After payment, please reply to this email with your transaction ID. The editor will verify receipt and '
          'confirm the publication schedule.\n'
          '\n'
          'Editorial Office\n'
          '${journal_name}\n'
          '${editor_email}',
  'html': '<p>Dear ${author_name},</p><h2>Your paper has been accepted</h2><p>We are pleased to accept '
          '<strong>${article_title}</strong> for publication in <strong>${journal_name}</strong>. Your official '
          'acceptance letter is attached.</p><p>Publication will proceed after receipt and verification of APC: '
          '<strong>${apc_currency} ${apc_amount}</strong>.</p><h3>Bank transfer details</h3><p '
          'style="white-space:pre-wrap">${bank_details}</p><p '
          'style="white-space:pre-wrap">${payment_instructions}</p><p><strong>After payment, reply to this email with '
          'your transaction ID.</strong> The editor will verify receipt and confirm the publication '
          'schedule.</p><p>Editorial Office<br>${journal_name}<br>${editor_email}</p>',
  'placeholders': ['apc_amount',
                   'apc_currency',
                   'app_name',
                   'article_title',
                   'author_name',
                   'bank_details',
                   'editor_email',
                   'email_header_description',
                   'email_header_name',
                   'frontend_url',
                   'journal_name',
                   'payment_instructions',
                   'platform_website_url',
                   'year']},
 {'name': 'article_payment_revision',
  'subject': 'Payment reference needs attention - ${journal_name}',
  'text': 'Dear ${author_name},\n'
          '\n'
          'We could not verify the payment for "${article_title}".\n'
          '${review_note}\n'
          'Please reply to this email with the correct transaction ID.\n'
          '\n'
          'Editorial Office\n'
          '${journal_name}',
  'html': '<p>Dear ${author_name},</p><h2>Please check your payment reference</h2><p>We could not verify payment for '
          '<strong>${article_title}</strong>.</p><p>${review_note}</p><p>Please reply to this email with the correct '
          'transaction ID.</p><p>Editorial Office<br>${journal_name}</p>',
  'placeholders': ['app_name',
                   'article_title',
                   'author_name',
                   'email_header_description',
                   'email_header_name',
                   'frontend_url',
                   'journal_name',
                   'platform_website_url',
                   'review_note',
                   'year']},
 {'name': 'article_payment_verified',
  'subject': 'Payment verified - your paper will publish within 7 days',
  'text': 'Dear ${author_name},\n'
          '\n'
          'Thank you. The editorial team has verified payment for "${article_title}" in ${journal_name}. Your paper '
          'will be published within 7 days.\n'
          '\n'
          'Editorial Office\n'
          '${journal_name}',
  'html': '<p>Dear ${author_name},</p><h2>Thank you for your payment</h2><p>Payment for '
          '<strong>${article_title}</strong> has been verified by the editorial team at '
          '${journal_name}.</p><p><strong>Your paper will be published within 7 days.</strong></p><p>Editorial '
          'Office<br>${journal_name}</p>',
  'placeholders': ['app_name',
                   'article_title',
                   'author_name',
                   'email_header_description',
                   'email_header_name',
                   'frontend_url',
                   'journal_name',
                   'platform_website_url',
                   'year']},
 {'name': 'article_received',
  'subject': 'Manuscript received - ${journal_name}',
  'text': 'Dear ${author_name},\n'
          '\n'
          'Thank you for submitting "${article_title}" to ${journal_name}. Your manuscript reference is '
          'ARTICLE-${article_id}. The editorial team will review your Word document and contact you with its '
          'decision.\n'
          '\n'
          'Editorial Office\n'
          '${journal_name}',
  'html': '<p>Dear ${author_name},</p><h2>Thank you for your submission</h2><p>We have received '
          '<strong>${article_title}</strong> for editorial review at ${journal_name}.</p><p>Reference: '
          '<strong>ARTICLE-${article_id}</strong></p><p>We will contact all authors once a decision has been '
          'made.</p><p>Editorial Office<br>${journal_name}</p>',
  'placeholders': ['app_name',
                   'article_id',
                   'article_title',
                   'author_name',
                   'email_header_description',
                   'email_header_name',
                   'frontend_url',
                   'journal_name',
                   'platform_website_url',
                   'year']},
 {'name': 'article_rejected',
  'subject': 'Editorial decision and revision comments - ${journal_name}',
  'text': 'Dear ${author_name},\n'
          '\n'
          'Following review, your manuscript "${article_title}" has not been accepted in its current form.\n'
          '\n'
          'Editor comments:\n'
          '${review_comments}\n'
          '\n'
          'Please address these comments and reply to this email with a revised Word document. The editor will upload '
          'your revision to the same manuscript record for a further review. Reference: ARTICLE-${article_id}.\n'
          '\n'
          'Editorial Office\n'
          '${journal_name}',
  'html': '<p>Dear ${author_name},</p><h2>Editorial decision: revision required</h2><p>Your manuscript '
          '<strong>${article_title}</strong> has been rejected in its current form following editorial review at '
          '${journal_name}.</p><h3>Comments from the editor</h3><p '
          'style="white-space:pre-wrap">${review_comments}</p><p>Please address the comments and <strong>reply to this '
          'email with your revised Word document</strong>. Your revision will be reviewed using the same manuscript '
          'reference: ARTICLE-${article_id}.</p><p>Editorial Office<br>${journal_name}</p>',
  'placeholders': ['app_name',
                   'article_id',
                   'article_title',
                   'author_name',
                   'email_header_description',
                   'email_header_name',
                   'frontend_url',
                   'journal_name',
                   'platform_website_url',
                   'review_comments',
                   'year']},
 {'name': 'contact_request',
  'subject': 'New JournalSetu contact request',
  'text': 'Name: ${sender_name}\nEmail: ${sender_email}\n\n${message}',
  'html': '<div style="white-space:pre-wrap;line-height:1.7">Name: ${sender_name}\n'
          'Email: ${sender_email}\n'
          '\n'
          '${message}</div>',
  'placeholders': ['app_name',
                   'email_header_description',
                   'email_header_name',
                   'frontend_url',
                   'message',
                   'platform_website_url',
                   'sender_email',
                   'sender_name',
                   'year']},
 {'name': 'deployment_received',
  'subject': 'Deployment request received: ${journal_name} V${version}',
  'text': 'Your request for ${journal_name} V${version}, with ${page_count} live pages, has been sent to the admin for '
          'review.\n'
          'View: ${journal_url}',
  'html': '<div style="white-space:pre-wrap;line-height:1.7">Your request for ${journal_name} V${version}, with '
          '${page_count} live pages, has been sent to the admin for review.\n'
          'View: ${journal_url}</div>\n'
          '<p style="margin-top:24px"><a style="display:inline-block;padding:10px '
          '16px;background:#214d3e;color:white;text-decoration:none;border-radius:5px" href="${journal_url}">View your '
          'journal</a></p>',
  'placeholders': ['app_name',
                   'email_header_description',
                   'email_header_name',
                   'frontend_url',
                   'journal_name',
                   'journal_url',
                   'page_count',
                   'platform_website_url',
                   'version',
                   'year']},
 {'name': 'deployment_requested',
  'subject': 'Deployment requested: ${journal_name} V${version}',
  'text': '${editor_name} requested deployment of ${journal_name} V${version}, with ${page_count} live pages.\n'
          'Review: ${review_url}',
  'html': '<div style="white-space:pre-wrap;line-height:1.7">${editor_name} requested deployment of ${journal_name} '
          'V${version}, with ${page_count} live pages.\n'
          'Review: ${review_url}</div>\n'
          '<p style="margin-top:24px"><a style="display:inline-block;padding:10px '
          '16px;background:#214d3e;color:white;text-decoration:none;border-radius:5px" href="${review_url}">Review '
          'deployment request</a></p>',
  'placeholders': ['app_name',
                   'editor_name',
                   'email_header_description',
                   'email_header_name',
                   'frontend_url',
                   'journal_name',
                   'page_count',
                   'platform_website_url',
                   'review_url',
                   'version',
                   'year']},
 {'name': 'doi_corrected',
  'subject': 'DOI metadata corrected',
  'text': 'Article: ${article_title}. ${doi_url}\nReview: ${review_url}',
  'html': '<div style="white-space:pre-wrap;line-height:1.7">Article: ${article_title}. ${doi_url}\n'
          'Review: ${review_url}</div>\n'
          '<p style="margin-top:24px"><a style="display:inline-block;padding:10px '
          '16px;background:#214d3e;color:white;text-decoration:none;border-radius:5px" href="${doi_url}">View '
          'corrected DOI</a></p>',
  'placeholders': ['app_name',
                   'article_title',
                   'doi_url',
                   'email_header_description',
                   'email_header_name',
                   'frontend_url',
                   'platform_website_url',
                   'review_url',
                   'year']},
 {'name': 'doi_prepared',
  'subject': 'DOI prepared for admin review',
  'text': 'Article: ${article_title}. Request #${request_id}. The reserved DOI is not active yet.\n'
          'Reserved DOI: ${reserved_doi}\n'
          'Review: ${review_url}',
  'html': '<div style="white-space:pre-wrap;line-height:1.7">Article: ${article_title}. Request #${request_id}. The '
          'reserved DOI is not active yet.\n'
          'Reserved DOI: ${reserved_doi}\n'
          'Review: ${review_url}</div>\n'
          '<p style="margin-top:24px"><a style="display:inline-block;padding:10px '
          '16px;background:#214d3e;color:white;text-decoration:none;border-radius:5px" href="${review_url}">Review '
          'prepared article</a></p>',
  'placeholders': ['app_name',
                   'article_title',
                   'email_header_description',
                   'email_header_name',
                   'frontend_url',
                   'platform_website_url',
                   'request_id',
                   'reserved_doi',
                   'review_url',
                   'year']},
 {'name': 'doi_registered',
  'subject': 'DOI registered',
  'text': 'Article: ${article_title}. ${doi_url}',
  'html': '<div style="white-space:pre-wrap;line-height:1.7">Article: ${article_title}. ${doi_url}</div>\n'
          '<p style="margin-top:24px"><a style="display:inline-block;padding:10px '
          '16px;background:#214d3e;color:white;text-decoration:none;border-radius:5px" href="${doi_url}">View '
          'registered DOI</a></p>',
  'placeholders': ['app_name',
                   'article_title',
                   'doi_url',
                   'email_header_description',
                   'email_header_name',
                   'frontend_url',
                   'platform_website_url',
                   'year']},
 {'name': 'doi_requested',
  'subject': 'DOI registration requested',
  'text': 'DOI registration requested for "${article_title}" in ${journal_name}. Reference #${request_id}.\n'
          'Review: ${review_url}',
  'html': '<div style="white-space:pre-wrap;line-height:1.7">DOI registration requested for "${article_title}" in '
          '${journal_name}. Reference #${request_id}.\n'
          'Review: ${review_url}</div>\n'
          '<p style="margin-top:24px"><a style="display:inline-block;padding:10px '
          '16px;background:#214d3e;color:white;text-decoration:none;border-radius:5px" href="${review_url}">Review DOI '
          'request</a></p>',
  'placeholders': ['app_name',
                   'article_title',
                   'email_header_description',
                   'email_header_name',
                   'frontend_url',
                   'journal_name',
                   'platform_website_url',
                   'request_id',
                   'review_url',
                   'year']},
 {'name': 'doi_sandbox_completed',
  'subject': 'DOI sandbox test completed',
  'text': 'Article: ${article_title}. This is a test record, not a production DOI.\n'
          'Test record: ${record_url}\n'
          'Review: ${review_url}',
  'html': '<div style="white-space:pre-wrap;line-height:1.7">Article: ${article_title}. This is a test record, not a '
          'production DOI.\n'
          'Test record: ${record_url}\n'
          'Review: ${review_url}</div>\n'
          '<p style="margin-top:24px"><a style="display:inline-block;padding:10px '
          '16px;background:#214d3e;color:white;text-decoration:none;border-radius:5px" href="${record_url}">View '
          'sandbox record</a></p>',
  'placeholders': ['app_name',
                   'article_title',
                   'email_header_description',
                   'email_header_name',
                   'frontend_url',
                   'platform_website_url',
                   'record_url',
                   'review_url',
                   'year']},
 {'name': 'legacy_doi',
  'subject': '${subject}',
  'text': '${body}',
  'html': '<div style="white-space:pre-wrap;line-height:1.7">${body}</div>',
  'placeholders': ['app_name',
                   'body',
                   'email_header_description',
                   'email_header_name',
                   'frontend_url',
                   'platform_website_url',
                   'subject',
                   'year']},
 {'name': 'manuscript_submission',
  'subject': 'New manuscript submission - ${journal_name}',
  'text': 'Journal: ${journal_name}\n'
          'Reference: ${submission_id}\n'
          'Submitted by: ${submitter_name} <${submitter_email}>\n'
          'Article: ${article_title}\n'
          'Authors: ${authors}\n'
          '\n'
          'How to Cite:\n'
          '${how_to_cite}\n'
          '\n'
          'Abstract / message:\n'
          '${abstract}',
  'html': '<div style="white-space:pre-wrap;line-height:1.7">Journal: ${journal_name}\n'
          'Reference: ${submission_id}\n'
          'Submitted by: ${submitter_name} &lt;${submitter_email}&gt;\n'
          'Article: ${article_title}\n'
          'Authors: ${authors}\n'
          '\n'
          'How to Cite:\n'
          '${how_to_cite}\n'
          '\n'
          'Abstract / message:\n'
          '${abstract}</div>',
  'placeholders': ['abstract',
                   'app_name',
                   'article_title',
                   'authors',
                   'email_header_description',
                   'email_header_name',
                   'frontend_url',
                   'how_to_cite',
                   'journal_name',
                   'platform_website_url',
                   'submission_id',
                   'submitter_email',
                   'submitter_name',
                   'year']},
 {'name': 'verification',
  'subject': 'Verify your JournalSetu email',
  'text': 'Welcome to JournalSetu!\n'
          '\n'
          'Verify your email within ${verification_minutes} minutes:\n'
          '${verification_url}\n'
          '\n'
          'If you did not register, ignore this email.',
  'html': '<div style="white-space:pre-wrap;line-height:1.7">Welcome to JournalSetu!\n'
          '\n'
          'Verify your email within ${verification_minutes} minutes:\n'
          '${verification_url}\n'
          '\n'
          'If you did not register, ignore this email.</div>\n'
          '<p style="margin-top:24px"><a style="display:inline-block;padding:10px '
          '16px;background:#214d3e;color:white;text-decoration:none;border-radius:5px" '
          'href="${verification_url}">Verify email</a></p>',
  'placeholders': ['app_name',
                   'email_header_description',
                   'email_header_name',
                   'frontend_url',
                   'platform_website_url',
                   'verification_minutes',
                   'verification_url',
                   'year']}]
LAYOUT = '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body style="margin:0;background:#f3f6f4;font-family:Arial,sans-serif;color:#243b36"><table role="presentation" style="width:100%;padding:24px"><tr><td><table role="presentation" style="width:100%;max-width:620px;margin:auto;background:white;border:1px solid #dce5df;border-radius:8px"><tr><td style="padding:20px 26px;background:#214d3e;color:white;font-size:24px;font-weight:bold">${email_header_name}<div style="font-size:13px;font-weight:normal;line-height:1.6;margin-top:6px;white-space:pre-wrap">${email_header_description}</div></td></tr><tr><td style="padding:26px"><h1 style="font-size:20px;margin:0 0 20px">${subject}</h1>${content}</td></tr><tr><td style="padding:16px 26px;border-top:1px solid #e4eae6;font-size:12px;color:#6b7d73">Powered by ${app_name} &middot; ${year}<br><a href="${platform_website_url}" style="color:#426d55">${platform_website_url}</a></td></tr></table></td></tr></table></body></html>'

def upgrade():
    op.create_table("email_templates", sa.Column("name",sa.String(80),primary_key=True), sa.Column("subject",sa.Text(),nullable=False), sa.Column("text",sa.Text(),nullable=False), sa.Column("html",sa.Text(),nullable=False), sa.Column("placeholders",sa.JSON(),nullable=False))
    op.create_table("journal_email_templates", sa.Column("journal_id",sa.Integer(),sa.ForeignKey("editor_journals.id",ondelete="CASCADE"),primary_key=True), sa.Column("name",sa.String(80),sa.ForeignKey("email_templates.name",ondelete="RESTRICT"),primary_key=True), sa.Column("subject",sa.Text(),nullable=False), sa.Column("text",sa.Text(),nullable=False), sa.Column("html",sa.Text(),nullable=False))
    op.create_table("email_template_layout", sa.Column("id",sa.Integer(),primary_key=True), sa.Column("html",sa.Text(),nullable=False))
    conn=op.get_bind()
    templates=sa.table("email_templates",sa.column("name"),sa.column("subject"),sa.column("text"),sa.column("html"),sa.column("placeholders",sa.JSON()))
    layout=sa.table("email_template_layout",sa.column("id"),sa.column("html"))
    conn.execute(templates.insert(),SEEDS)
    conn.execute(layout.insert(),{"id":1,"html":LAYOUT})
    conn.execute(sa.text("INSERT INTO journal_email_templates (journal_id,name,subject,text,html) SELECT j.id,t.name,t.subject,t.text,t.html FROM editor_journals j CROSS JOIN email_templates t"))

def downgrade():
    op.drop_table("journal_email_templates")
    op.drop_table("email_template_layout")
    op.drop_table("email_templates")
