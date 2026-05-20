import os
import urllib.request
import qrcode
from PIL import Image, ImageDraw, ImageFont
from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch, mm
from reportlab.lib.utils import ImageReader
from models import db, Bag, QRCode
from utils.gdrive_service import upload_pdf_to_drive

def ensure_font_exists():
    font_dir = os.path.join('static', 'fonts')
    font_path = os.path.join(font_dir, 'Roboto-Black.ttf')
    if not os.path.exists(font_path):
        os.makedirs(font_dir, exist_ok=True)
        # Download Roboto-Black which supports Rupee symbol
        url = "https://github.com/googlefonts/roboto/raw/main/src/hinted/Roboto-Black.ttf"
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
            
            # Target size in mm → convert to pixels (assuming 300 DPI)
            dpi = 300
            width_mm, height_mm = 37, 25
            width_px = int(width_mm / 25.4 * dpi)
            height_px = int(height_mm / 25.4 * dpi)

            # Use Resampling.LANCZOS instead of ANTIALIAS
            img = img.resize((width_px, height_px), Image.Resampling.LANCZOS)
            
            # Add text to center if amount is present
            if amount_val:
                text = f"₹ {amount_val}"
                draw = ImageDraw.Draw(img)
                img_w, img_h = img.size
                
                # Start with a large font and scale down if it's too wide
                current_font_size = 80
                try:
                    font = ImageFont.truetype(font_path, current_font_size)
                except IOError:
                    font = ImageFont.load_default()
                    
                try:
                    left, top, right, bottom = font.getbbox(text)
                    text_w = right - left
                    text_h = bottom - top
                except AttributeError:
                    text_w, text_h = draw.textsize(text, font=font)
                    left, top = 0, 0
                
                # Max width for the text so it doesn't cover too much of the QR code
                max_text_width = int(img_w * 0.55)
                if text_w > max_text_width:
                    scale = max_text_width / text_w
                    current_font_size = int(current_font_size * scale)
                    try:
                        font = ImageFont.truetype(font_path, current_font_size)
                        left, top, right, bottom = font.getbbox(text)
                        text_w = right - left
                        text_h = bottom - top
                    except Exception:
                        pass

                # Position text such that its visual bounding box is exactly centered
                x = (img_w - text_w) // 2 - left
                y = (img_h - text_h) // 2 - top
                
                # Draw white box behind text (with padding)
                padding = 8
                box_left = x + left - padding
                box_top = y + top - padding
                box_right = x + left + text_w + padding
                box_bottom = y + top + text_h + padding
                
                draw.rectangle([box_left, box_top, box_right, box_bottom], fill="white")
                
                # Draw text
                draw.text((x, y), text, font=font, fill="black")
            
            # Save to BytesIO for PDF rendering
            img_buffer = BytesIO()
            img.save(img_buffer, format="PNG", dpi=(dpi, dpi))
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
    
    label_width = 37 * mm
    label_height = 25 * mm
    gap_x = 3 * mm
    gap_y = 3 * mm
    
    cols = 2
    
    # Page dimensions for a 2-up thermal roll row (including gaps)
    page_width = (label_width * cols) + (gap_x * (cols - 1))
    page_height = label_height + gap_y
    c = canvas.Canvas(pdf_path, pagesize=(page_width, page_height))
    
    x = 0
    # In ReportLab, origin (0,0) is bottom-left. Draw labels starting above the gap.
    y = gap_y
    col_idx = 0
    
    for qr_id, img_buffer in qr_images_data:
        # Draw QR code to completely fill the 37x25mm label
        image = ImageReader(img_buffer)
        c.drawImage(image, x, y, width=label_width, height=label_height)
        
        # Draw text label below QR
        c.setFont("Helvetica", 6)
        text_width = c.stringWidth(qr_id, "Helvetica", 6)
        text_x = x + (label_width - text_width) / 2
        # White background rectangle for the text to be visible over the QR code
        c.setFillColorRGB(1, 1, 1)
        c.rect(text_x - 1*mm, y + 0.5*mm, text_width + 2*mm, 2*mm, stroke=0, fill=1)
        c.setFillColorRGB(0, 0, 0)
        c.drawString(text_x, y + 1 * mm, qr_id)
        
        col_idx += 1
        x += label_width + gap_x
        
        # If we reached columns limit, end the page (the row)
        if col_idx >= cols:
            c.showPage() # Start a new page for the next row
            col_idx = 0
            x = 0
                
    # Save PDF (if there were leftovers, they get saved on the last partial page)
    c.save()
    
    # Upload to Google Drive
    try:
        upload_pdf_to_drive(pdf_path, pdf_filename)
    except Exception as e:
        print(f"Failed to upload to Google Drive: {e}")
    
    # Return the relative URL for the browser to access
    return f"/static/pdfs/{pdf_filename}", bag_id
