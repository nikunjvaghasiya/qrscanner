import os
import urllib.request
import qrcode
from PIL import Image, ImageDraw, ImageFont
from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from models import db, Bag, QRCode

def ensure_font_exists():
    font_dir = os.path.join('static', 'fonts')
    font_path = os.path.join(font_dir, 'Roboto-Regular.ttf')
    if not os.path.exists(font_path):
        os.makedirs(font_dir, exist_ok=True)
        # Download Roboto-Regular which supports Rupee symbol
        url = "https://github.com/googlefonts/roboto/raw/main/src/hinted/Roboto-Regular.ttf"
        urllib.request.urlretrieve(url, font_path)
    return font_path

def generate_qrs_for_bag(bag_name, items):
    """
    Creates a Bag and associated QRCodes in the database, 
    and returns a PDF containing the rendered QR codes.
    """
    # 1. Create a unique Bag ID
    last_bag = Bag.query.order_by(Bag.bag_id.desc()).first()
    if last_bag:
        last_num = int(last_bag.bag_id.replace("BAG", ""))
        new_num = last_num + 1
    else:
        new_num = 1
        
    bag_id = f"BAG{new_num:03d}"
    
    # Calculate total quantity
    total_quantity = sum(int(item.get('quantity', 0)) for item in items)
    
    # 2. Insert the Bag
    new_bag = Bag(bag_id=bag_id, name=bag_name, qty=total_quantity)
    db.session.add(new_bag)
    
    # 3. Create QR Codes in DB and generate images
    qr_images_data = []
    
    font_path = ensure_font_exists()
    try:
        font = ImageFont.truetype(font_path, 20)
    except IOError:
        font = ImageFont.load_default()

    qr_counter = 1
    for item in items:
        amount_val = item.get('amount', '')
        qty = int(item.get('quantity', 0))
        
        for _ in range(qty):
            qr_id = f"{bag_id}-{qr_counter:04d}"
            new_qr = QRCode(qr_id=qr_id, bag_id=bag_id, amount=str(amount_val))
            db.session.add(new_qr)
            
            # Generate the QR Code image
            qr = qrcode.QRCode(
                version=2,
                error_correction=qrcode.constants.ERROR_CORRECT_H,
                box_size=10,
                border=4,
            )
            qr.add_data(qr_id)
            qr.make(fit=True)

            img = qr.make_image(fill_color="black", back_color="white").convert('RGB')
            
            # Add text to center if amount is present
            if amount_val:
                text = f"₹ {amount_val}"
                draw = ImageDraw.Draw(img)
                
                # Calculate text size
                try:
                    left, top, right, bottom = font.getbbox(text)
                    text_w = right - left
                    text_h = bottom - top
                except AttributeError:
                    text_w, text_h = draw.textsize(text, font=font)
                    
                img_w, img_h = img.size
                
                # Position text in center
                x = (img_w - text_w) // 2
                y = (img_h - text_h) // 2
                
                # Draw white box behind text
                padding = 5
                draw.rectangle([x - padding, y - padding, x + text_w + padding, y + text_h + padding], fill="white")
                
                # Draw text
                draw.text((x, y), text, font=font, fill="black")
            
            # Save to BytesIO for PDF rendering
            img_buffer = BytesIO()
            img.save(img_buffer, format="PNG")
            img_buffer.seek(0)
            
            qr_images_data.append((qr_id, img_buffer))
            qr_counter += 1
        
    # Commit database changes
    db.session.commit()
    
    # 4. Generate PDF
    pdf_filename = f"{bag_id}_qrs.pdf"
    pdf_path = os.path.join('static', 'pdfs', pdf_filename)
    
    # Ensure directory exists
    os.makedirs(os.path.dirname(pdf_path), exist_ok=True)
    
    c = canvas.Canvas(pdf_path, pagesize=letter)
    width, height = letter
    
    # Configuration for grid layout
    cols = 4
    rows = 5
    qr_size = 1.5 * inch
    margin_x = (width - (cols * qr_size)) / 2
    margin_y = height - qr_size - 1 * inch
    
    x = margin_x
    y = margin_y
    col_idx = 0
    row_idx = 0
    
    for qr_id, img_buffer in qr_images_data:
        # Draw QR code
        image = ImageReader(img_buffer)
        c.drawImage(image, x, y, width=qr_size, height=qr_size)
        
        # Draw text label below QR
        c.setFont("Helvetica", 10)
        text_width = c.stringWidth(qr_id, "Helvetica", 10)
        c.drawString(x + (qr_size - text_width) / 2, y - 12, qr_id)
        
        col_idx += 1
        x += qr_size
        
        if col_idx >= cols:
            col_idx = 0
            x = margin_x
            row_idx += 1
            y -= (qr_size + 0.5 * inch)
            
            if row_idx >= rows:
                c.showPage() # Start new page
                row_idx = 0
                y = margin_y
                
    c.save()
    
    # Return the relative URL for the browser to access
    return f"/static/pdfs/{pdf_filename}", bag_id
