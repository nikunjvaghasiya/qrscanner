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
    
    # Page dimensions for 4-up 25mm x 25mm label roll
    page_width = 104 * mm
    page_height = 25 * mm
    c = canvas.Canvas(pdf_path, pagesize=(page_width, page_height))
    
    # Configuration for row layout
    cols = 4
    label_width = 25 * mm
    margin_x = (page_width - (cols * label_width)) / 2
    
    # QR dimensions
    qr_size = 21 * mm # Leaves 4mm at the bottom for text
    
    x = margin_x
    col_idx = 0
    
    for qr_id, img_buffer in qr_images_data:
        # We need to center the QR code horizontally within the 25mm block
        qr_x_offset = (label_width - qr_size) / 2
        
        # Draw QR code (leaving 4mm from the bottom)
        image = ImageReader(img_buffer)
        c.drawImage(image, x + qr_x_offset, 4 * mm, width=qr_size, height=qr_size)
        
        # Draw text label below QR
        c.setFont("Helvetica", 6)
        text_width = c.stringWidth(qr_id, "Helvetica", 6)
        # Center the text horizontally
        text_x = x + (label_width - text_width) / 2
        c.drawString(text_x, 1 * mm, qr_id)
        
        col_idx += 1
        x += label_width
        
        # If we reached 4 columns, end the page (the row)
        if col_idx >= cols:
            c.showPage() # Start a new page for the next row
            col_idx = 0
            x = margin_x
                
    # Save PDF (if there were leftovers, they get saved on the last partial page)
    c.save()
    
    # Return the relative URL for the browser to access
    return f"/static/pdfs/{pdf_filename}", bag_id
