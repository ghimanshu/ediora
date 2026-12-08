"""Private account settings and validated, journal-scoped logo uploads."""
import base64
import binascii
import json
import warnings
from decimal import Decimal
from io import BytesIO
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session
from cryptography.fernet import Fernet, MultiFernet, InvalidToken
from PIL import Image, UnidentifiedImageError
from app.config import settings
from app.database import get_db
from app.models import Editor, EditorAccountSettings, now
from app.journal_routes import editor_account, own_journal, journal_output
from app.journal_schemas import JournalOutput

router=APIRouter(prefix="/api/v1/editor")

class BankDetails(BaseModel):
    account_holder: str = Field(min_length=1,max_length=150)
    bank_name: str = Field(min_length=1,max_length=150)
    account_number: SecretStr = Field(min_length=4,max_length=64)
    branch: str = Field(default="",max_length=150)
    routing_code: str = Field(default="",max_length=50,description="IFSC, routing number or sort code")
    swift_code: str = Field(default="",max_length=20)
    iban: str = Field(default="",max_length=34)
    country: str = Field(min_length=2,max_length=100)
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)

class AccountUpdate(BaseModel):
    bank_details: BankDetails | None = None
    apc_amount: Decimal | None = Field(default=None,ge=0,le=999999999,decimal_places=2,allow_inf_nan=False)
    apc_currency: str | None = Field(default=None,pattern=r"^[A-Z]{3}$")
    model_config=ConfigDict(extra="forbid")

def cipher():
    try:
        keys=[key.strip() for key in settings.bank_encryption_keys.get_secret_value().split(",") if key.strip()]
        if not keys: raise ValueError()
        return MultiFernet([Fernet(key.encode()) for key in keys])
    except (ValueError,TypeError):
        raise HTTPException(503,"Bank details encryption is not configured. Contact the administrator.")

def account_output(row,editor_id):
    bank=None
    if row and row.bank_ciphertext:
        try:
            envelope=json.loads(cipher().decrypt(row.bank_ciphertext.encode()))
            if envelope["editor_id"]!=editor_id: raise ValueError()
            bank=envelope["bank_details"]
        except (InvalidToken,ValueError,KeyError,TypeError):
            raise HTTPException(503,"Bank details cannot be read securely. Contact the administrator.")
    return {"bank_details":bank,"apc_amount":row.apc_amount if row else "0.00","apc_currency":row.apc_currency if row else "INR","apc_configured":getattr(row,"apc_configured",False) if row else False}

@router.get("/account-settings")
def get_account(response:Response,editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store, private"
    return account_output(db.get(EditorAccountSettings,editor.id),editor.id)

@router.patch("/account-settings")
def update_account(data:AccountUpdate,response:Response,editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    db.scalar(select(Editor).where(Editor.id==editor.id).with_for_update())
    row=db.get(EditorAccountSettings,editor.id)
    if not row:
        row=EditorAccountSettings(editor_id=editor.id,apc_amount="0.00",apc_currency="INR");db.add(row)
    if "bank_details" in data.model_fields_set:
        if data.bank_details is None: row.bank_ciphertext=None
        else:
            bank=data.bank_details.model_dump();bank["account_number"]=data.bank_details.account_number.get_secret_value()
            row.bank_ciphertext=cipher().encrypt(json.dumps({"editor_id":editor.id,"bank_details":bank}).encode()).decode()
    if data.apc_amount is not None:
        row.apc_amount=format(data.apc_amount,".2f");row.apc_configured=True
    if data.apc_currency is not None: row.apc_currency=data.apc_currency
    result=account_output(row,editor.id)
    db.commit();response.headers["Cache-Control"]="no-store, private"
    return result

class LogoUpload(BaseModel):
    image_base64: str | None = Field(default=None,max_length=2800000)
    model_config=ConfigDict(extra="forbid")

def normalized_logo(value):
    try:
        content=base64.b64decode(value,validate=True)
        if not content or len(content)>2000000: raise ValueError()
        with warnings.catch_warnings():
            warnings.simplefilter("error",Image.DecompressionBombWarning)
            with Image.open(BytesIO(content)) as image:
                if image.format not in {"PNG","JPEG","WEBP"} or image.width*image.height>16000000: raise ValueError()
                image.load();image.thumbnail((800,400));clean=Image.new("RGBA",image.size);clean.paste(image.convert("RGBA"))
                output=BytesIO();clean.save(output,format="PNG")
        return "data:image/png;base64,"+base64.b64encode(output.getvalue()).decode()
    except (ValueError,binascii.Error,UnidentifiedImageError,OSError,Image.DecompressionBombError,Image.DecompressionBombWarning):
        raise HTTPException(422,"Upload a valid PNG, JPEG or WebP logo up to 2 MB and 16 megapixels")

@router.patch("/journal/logo",response_model=JournalOutput)
def upload_logo(data:LogoUpload,journal_id:int=Query(gt=0),editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    journal=own_journal(db,editor.id,journal_id)
    journal.logo_data_url=normalized_logo(data.image_base64) if data.image_base64 is not None else None
    journal.updated_at=now();db.commit()
    return journal_output(db,journal)
