import qrcode
from PIL import Image
import os

def generate_qr(data, filename="qr_code.png"):
    # Create QR code
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")

    # Target size in mm → convert to pixels (assuming 300 DPI)
    dpi = 300
    width_mm, height_mm = 37, 25
    width_px = int(width_mm / 25.4 * dpi)
    height_px = int(height_mm / 25.4 * dpi)

    # ✅ Use Resampling.LANCZOS instead of ANTIALIAS
    img = img.resize((width_px, height_px), Image.Resampling.LANCZOS)

    # Save in the same directory as the script
    script_dir = os.path.dirname(os.path.abspath(__file__))
    save_path = os.path.join(script_dir, filename)

    img.save(save_path, dpi=(dpi, dpi))
    print(f"QR code saved at: {save_path}")

# Example usage
generate_qr("https://example.com", "qr_code.png")
