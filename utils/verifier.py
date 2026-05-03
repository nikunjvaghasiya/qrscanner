from models import db, QRCode, ScanLog, DispatchLog
from datetime import datetime, timezone

def dispatch_bag(bag_id, vendor_id):
    """
    Assigns a bag to a vendor and marks its QRs as DISPATCHED.
    """
    # Create dispatch log
    dispatch = DispatchLog(bag_id=bag_id, vendor_id=vendor_id)
    db.session.add(dispatch)
    
    # Update QR code statuses
    qrs = QRCode.query.filter_by(bag_id=bag_id).all()
    for qr in qrs:
        if qr.status == 'CREATED':
            qr.status = 'DISPATCHED'
            
    db.session.commit()
    return {"success": True, "message": f"Bag {bag_id} dispatched to {vendor_id}"}

def verify_scan(qr_id, returning_vendor_id):
    """
    Implements the 3-layer verification logic for a returning QR code.
    """
    # Check 1: Is this QR even in our system?
    qr = QRCode.query.filter_by(qr_id=qr_id).first()
    if not qr:
        return _log_and_return(qr_id, returning_vendor_id, 'unknown_qr', "QR not found in system")

    # Check 2: Has this QR been scanned before? (Duplicate check)
    previous_scan = ScanLog.query.filter_by(qr_id=qr_id).first()
    if previous_scan and qr.status == 'RETURNED':
        return _log_and_return(qr_id, returning_vendor_id, 'duplicate', f"Already scanned by {previous_scan.scanned_by}")

    # Check 3: Does returning vendor match dispatched vendor?
    dispatch = DispatchLog.query.filter_by(bag_id=qr.bag_id).order_by(DispatchLog.dispatched_at.desc()).first()
    if not dispatch:
        return _log_and_return(qr_id, returning_vendor_id, 'not_dispatched', "Bag was never dispatched")
        
    if dispatch.vendor_id != returning_vendor_id:
        return _log_and_return(qr_id, returning_vendor_id, 'wrong_vendor', f"Expected {dispatch.vendor_id}")

    # All checks passed! Mark as RETURNED
    qr.status = 'RETURNED'
    
    # Record successful scan
    scan = ScanLog(
        qr_id=qr_id,
        scanned_by=returning_vendor_id,
        scan_count=1 if not previous_scan else previous_scan.scan_count + 1,
        flag='success'
    )
    db.session.add(scan)
    db.session.commit()
    
    return {
        "success": True, 
        "flag": "success", 
        "message": f"Verified and marked returned for {qr_id}",
        "qr_id": qr_id
    }

def _log_and_return(qr_id, scanned_by, flag_type, error_msg):
    """
    Logs a flagged scan and returns the error.
    """
    # If the QR exists in system, log it to the QR, else log it with a None relationship 
    # (or in this case, Postgres will fail if qr_id doesn't exist, so we only log if qr exists, or we skip foreign key constraint for unknown QRs).
    # Since qr_id is a foreign key, we can't insert a ScanLog for an unknown QR without violating the constraint.
    # For now, we will only DB log it if it's not an 'unknown_qr' flag.
    if flag_type != 'unknown_qr':
        scan = ScanLog(
            qr_id=qr_id,
            scanned_by=scanned_by,
            scan_count=1,
            flag=flag_type
        )
        db.session.add(scan)
        db.session.commit()
        
    return {
        "success": False,
        "flag": flag_type,
        "message": error_msg,
        "qr_id": qr_id
    }
