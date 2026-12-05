import base64
from io import BytesIO
from zipfile import ZipFile
import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr
from PIL import Image
from test_api import client,setup,authenticate,auth_headers,SessionLocal,payload
from test_journal_publishing import new_draft
from app.config import settings
from app.models import EditorAccountSettings,EditorJournal,Editor,EditorJournalPage
from app.website_export import build_website_zip
from app.deployment_routes import frozen_zip

BANK={"account_holder":"Jane Example","bank_name":"Example Bank","account_number":"123456789012","country":"India","branch":"Main","routing_code":"EXAM0001234","swift_code":"EXAMPLE1","iban":""}

@pytest.fixture
def private_account(client,setup,monkeypatch):
    monkeypatch.setattr(settings,"bank_encryption_keys",SecretStr(Fernet.generate_key().decode()))
    headers=auth_headers(client,authenticate(client,setup))
    return headers

def test_bank_encryption_identity_binding_and_account_charges(client,private_account,monkeypatch):
    headers=private_account;url="/api/v1/editor/account-settings"
    assert client.get(url).status_code==401
    assert client.get(url,headers=headers).json()=={"bank_details":None,"apc_amount":"0.00","apc_currency":"INR"}
    response=client.patch(url,headers=headers,json={"bank_details":BANK,"apc_amount":"1200.50","apc_currency":"INR"})
    assert response.status_code==200,response.text
    assert response.json()["bank_details"]==BANK and response.json()["apc_amount"]=="1200.50"
    assert "no-store" in response.headers["cache-control"]
    identity=client.get("/api/v1/auth/me",headers=headers).json()
    assert "bank_details" not in identity
    with SessionLocal() as db:
        row=db.get(EditorAccountSettings,identity['id']);encrypted=row.bank_ciphertext
        assert BANK['account_number'] not in encrypted and BANK['bank_name'] not in encrypted
    assert client.patch(url,headers=headers,json={"apc_amount":"-1"}).status_code==422
    assert client.patch(url,headers=headers,json={"apc_amount":"1.999"}).status_code==422
    assert client.patch(url,headers=headers,json={"apc_currency":"invalid"}).status_code==422
    assert client.patch(url,headers=headers,json={"editor_id":999}).status_code==422
    assert client.patch(url,headers={**headers,"X-Editor-Code":"zzzzzzzz"},json={"bank_details":BANK}).status_code==403
    # Re-encryption uses the newest key while existing values remain readable.
    old=settings.bank_encryption_keys.get_secret_value()
    monkeypatch.setattr(settings,"bank_encryption_keys",SecretStr(Fernet.generate_key().decode()+","+old))
    assert client.get(url,headers=headers).json()['bank_details']==BANK
    assert client.patch(url,headers=headers,json={"apc_amount":"50.00"}).json()['bank_details']==BANK
    # Authenticated payload includes owner; copying ciphertext between accounts is rejected.
    with SessionLocal() as db:
        row=db.get(EditorAccountSettings,identity['id'])
        from app.account_routes import cipher
        import json
        row.bank_ciphertext=cipher().encrypt(json.dumps({"editor_id":identity['id']+1,"bank_details":BANK}).encode()).decode();db.commit()
    assert client.get(url,headers=headers).status_code==503
    assert client.patch(url,headers=headers,json={"bank_details":None}).status_code==200
    assert client.get(url,headers=headers).json()['bank_details'] is None

def test_missing_key_never_stores_plaintext(client,private_account,monkeypatch):
    monkeypatch.setattr(settings,"bank_encryption_keys",SecretStr(""))
    response=client.patch('/api/v1/editor/account-settings',headers=private_account,json={"bank_details":BANK})
    assert response.status_code==503
    with SessionLocal() as db: assert db.query(EditorAccountSettings).count()==0

def test_other_editor_cannot_access_private_bank_settings(client,private_account,setup):
    assert client.patch('/api/v1/editor/account-settings',headers=private_account,json={"bank_details":BANK}).status_code==200
    import re
    other={**payload,"email":"bank-other@example.com"}
    client.post('/api/v1/auth/register',json=other)
    code=re.search(r'token=([^\s]+)',setup[-1][2]).group(1)
    client.post('/api/v1/auth/verify-email',json={"token":code})
    token=client.post('/api/v1/auth/login',json={"email":other['email'],"password":other['password']}).json()['access_token']
    headers=auth_headers(client,token)
    assert client.get('/api/v1/editor/account-settings',headers=headers).json()['bank_details'] is None
    journal=new_draft(client,private_account)
    assert client.patch(f'/api/v1/editor/journal/logo?journal_id={journal["id"]}',headers=headers,json={"image_base64":None}).status_code==404
    assert client.get('/api/v1/editor/account-settings?editor_code='+private_account['X-Editor-Code'],headers=headers).status_code==403

def test_logo_validation_preview_zip_and_saved_version(client,private_account):
    headers=private_account;journal=new_draft(client,headers)
    url=f'/api/v1/editor/journal/logo?journal_id={journal["id"]}'
    image=BytesIO();Image.new('RGB',(1000,300),'navy').save(image,'JPEG')
    data=base64.b64encode(image.getvalue()).decode()
    response=client.patch(url,headers=headers,json={"image_base64":data})
    assert response.status_code==200,response.text
    logo=response.json()['logo_data_url'];assert logo.startswith('data:image/png;base64,')
    with Image.open(BytesIO(base64.b64decode(logo.split(',')[1]))) as img: assert img.width==800 and img.height==240
    public=f'/api/v1/public/journals/{journal["editor_code"]}/{journal["slug"]}'
    preview=client.get(public,headers=headers).json();assert preview['logo_data_url']==logo
    assert 'bank_details' not in preview
    with SessionLocal() as db:
        row=db.get(EditorJournal,journal['id']);owner=db.get(Editor,row.editor_id)
        pages=db.query(EditorJournalPage).filter_by(journal_id=row.id).all()
        archive=build_website_zip(row,pages,owner.public_code)
        frozen,count=frozen_zip(db,row,pages,owner)
    with ZipFile(BytesIO(archive)) as z:
        assert z.read(journal['slug']+'/assets/journal-logo.png').startswith(b'\x89PNG')
        for name in z.namelist():
            if name.endswith('.html'): assert 'src="assets/journal-logo.png"' in z.read(name).decode()
    with ZipFile(BytesIO(frozen)) as z: assert 'assets/journal-logo.png' in z.namelist()
    for bad in [base64.b64encode(b'<svg onload="bad()"></svg>').decode(),'invalid-base64']:
        assert client.patch(url,headers=headers,json={"image_base64":bad}).status_code==422
    assert client.get(public,headers=headers).json()['logo_data_url']==logo
    assert client.patch(url,headers=headers,json={"image_base64":None}).json()['logo_data_url'] is None
