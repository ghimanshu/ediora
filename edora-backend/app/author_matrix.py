"""Journal totals; only aggregate counts are public."""
from sqlalchemy import select
from app.models import JournalArticle, JournalAccount, Editor, ReviewerAssignment

def author_matrix(db, journal_id):
    rows = db.scalars(select(JournalArticle).where(JournalArticle.journal_id == journal_id)).all()
    accounts = db.execute(select(JournalAccount, Editor).join(Editor, Editor.id == JournalAccount.user_id).where(JournalAccount.journal_id == journal_id)).all()
    profiles = {user.email.strip().casefold(): membership for membership, user in accounts}
    authors, institutions, countries, states = set(), set(), set(), set()
    def clean(value): return " ".join(str(value or "").split()).casefold()
    for article in rows:
        details = article.author_details or []
        for index, name in enumerate(article.authors or []):
            person = details[index] if index < len(details) else {}
            email = clean(person.get("email"))
            authors.add(email or clean(name))
            profile = profiles.get(email)
            institution = clean(person.get("institution") or person.get("affiliation") or (profile.institution if profile else ""))
            country = clean(person.get("country") or (profile.country if profile else ""))
            state = clean(person.get("state") or (profile.state if profile else ""))
            if institution: institutions.add(institution)
            if country: countries.add(country)
            if state: states.add((country, state))
    authors.discard("")
    reviewers = {user.id for membership, user in accounts if user.role == "reviewer" and user.is_active}
    reviewers.update(db.scalars(select(ReviewerAssignment.reviewer_id).join(JournalArticle, JournalArticle.id == ReviewerAssignment.article_id).join(Editor, Editor.id == ReviewerAssignment.reviewer_id).where(JournalArticle.journal_id == journal_id, ReviewerAssignment.revoked_at.is_(None), Editor.is_active.is_(True))).all())
    return {"published": sum(bool(a.is_published) and a.status == "Published" for a in rows), "submitted": len(rows), "authors": len(authors), "reviewers": len(reviewers), "institutions": len(institutions), "countries": len(countries), "states": len(states)}
