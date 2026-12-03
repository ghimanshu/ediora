"""Preserve manuscript pages and append a DOI citation sheet for admin approval."""
from io import BytesIO
from html import escape
from pypdf import PdfReader, PdfWriter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

def prepare_pdf(original,metadata,doi):
    source=PdfReader(BytesIO(original),strict=True)
    if source.is_encrypted or not source.pages or len(source.pages)>2000: raise ValueError("PDF must be readable and contain pages")
    # Reject active PDF content; generated output excludes document-level JavaScript/attachments.
    writer=PdfWriter()
    for page in source.pages:
        if page.get("/AA"): raise ValueError("PDF page actions are not supported")
        for reference in page.get("/Annots",[]):
            annotation=reference.get_object()
            action=annotation.get("/A",{})
            if hasattr(action,"get_object"): action=action.get_object()
            if annotation.get("/AA") or action.get("/S") not in (None,"/URI","/GoTo"):
                raise ValueError("Active PDF annotations are not supported")
            if action.get("/S")=="/URI" and not str(action.get("/URI","")).lower().startswith(("https://","http://","mailto:")):
                raise ValueError("Unsupported PDF link")
        writer.add_page(page)
    citation=BytesIO();styles=getSampleStyleSheet();url="https://doi.org/"+doi
    SimpleDocTemplate(citation).build([
        Paragraph("Article citation",styles["Heading1"]),
        Paragraph(escape(metadata["title"]),styles["Heading2"]),
        Paragraph(escape("; ".join(c["name"] for c in metadata["creators"])),styles["Normal"]),Spacer(1,16),
        Paragraph(escape(metadata["journal_title"])+" ? "+escape(metadata["publication_date"]),styles["Normal"]),
        Paragraph('<a href="'+escape(url,quote=True)+'">'+escape(url)+'</a>',styles["Normal"]),
        Paragraph("License: "+escape(metadata["license"]),styles["Normal"])])
    writer.append(PdfReader(BytesIO(citation.getvalue())))
    output=BytesIO();writer.write(output)
    if len(output.getvalue())>10*1024*1024: raise ValueError("Prepared PDF exceeds size limit")
    return output.getvalue()
