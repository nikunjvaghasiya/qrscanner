from flask import Flask, jsonify, request, render_template, send_file
from config import Config
from models import db, Bag, QRCode
from utils.qr_generator import generate_qrs_for_bag

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize Flask extensions here
    db.init_app(app)

    # Define routes here
    @app.route('/')
    def index():
        # Fetch some stats for the dashboard
        total_bags = Bag.query.count()
        total_qrs = QRCode.query.count()
        recent_bags = Bag.query.order_by(Bag.created_at.desc()).limit(5).all()
        return render_template('dashboard.html', total_bags=total_bags, total_qrs=total_qrs, recent_bags=recent_bags)

    @app.route('/generate')
    def generate_page():
        return render_template('generate.html')

    @app.route('/api/generate', methods=['POST'])
    def api_generate():
        data = request.json
        bag_name = data.get('bag_name')
        items = data.get('items')

        if not bag_name or not items or not isinstance(items, list) or len(items) == 0:
            return jsonify({"error": "bag_name and at least one item are required"}), 400
            
        existing_bag = Bag.query.filter_by(name=bag_name).first()
        if existing_bag:
            return jsonify({"error": f"A bag with the name '{bag_name}' already exists. Please choose a unique name."}), 400

        total_quantity = 0
        for item in items:
            try:
                qty = int(item.get('quantity', 0))
                if qty <= 0:
                    return jsonify({"error": "quantity for each item must be greater than 0"}), 400
                total_quantity += qty
            except ValueError:
                return jsonify({"error": "quantity must be a number"}), 400

        if total_quantity > 1000:
            return jsonify({"error": "total quantity must be less than or equal to 1000"}), 400

        try:
            pdf_url, bag_id = generate_qrs_for_bag(bag_name, items)
            
            return jsonify({
                "success": True, 
                "message": "Generated successfully", 
                "pdf_url": pdf_url, 
                "bag_id": bag_id
            }), 200
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 500

    @app.route('/dispatch')
    def dispatch_page():
        bags = Bag.query.order_by(Bag.created_at.desc()).all()
        return render_template('dispatch.html', bags=bags)

    @app.route('/api/dispatch', methods=['POST'])
    def api_dispatch():
        from utils.verifier import dispatch_bag
        data = request.json
        bag_id = data.get('bag_id')
        vendor_id = data.get('vendor_id')

        if not bag_id or not vendor_id:
            return jsonify({"error": "bag_id and vendor_id required"}), 400

        try:
            result = dispatch_bag(bag_id, vendor_id)
            return jsonify(result), 200
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 500

    @app.route('/scanner')
    def scanner_page():
        from models import DispatchLog
        vendors = db.session.query(DispatchLog.vendor_id).distinct().all()
        vendor_ids = [v[0] for v in vendors]
        return render_template('scanner.html', vendors=vendor_ids)

    @app.route('/api/scan', methods=['POST'])
    def api_scan():
        from utils.verifier import verify_scan
        data = request.json
        qr_id = data.get('qr_id')
        returning_vendor_id = data.get('vendor_id')

        if not qr_id or not returning_vendor_id:
            return jsonify({"error": "qr_id and vendor_id required"}), 400

        try:
            result = verify_scan(qr_id, returning_vendor_id)
            status_code = 200 if result['success'] else 400
            return jsonify(result), status_code
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 500

    @app.route('/bags')
    def bags_list():
        bags = Bag.query.order_by(Bag.created_at.desc()).all()
        return render_template('bags.html', bags=bags)

    @app.route('/tracker')
    def tracker_page():
        qrs = QRCode.query.options(db.joinedload(QRCode.bag)).order_by(QRCode.created_at.desc()).all()
        bags = Bag.query.all()
        
        # Analytics
        total_qrs = len(qrs)
        scanned_qrs = sum(1 for qr in qrs if qr.status == 'RETURNED')
        
        # Distinct values for filters
        distinct_amounts = list(set(qr.amount for qr in qrs if qr.amount))
        distinct_statuses = list(set(qr.status for qr in qrs))
        distinct_bags = list(set(qr.bag_id for qr in qrs))
        
        analytics = {
            'total_qrs': total_qrs,
            'scanned_qrs': scanned_qrs,
            'scan_rate': round((scanned_qrs / total_qrs * 100) if total_qrs > 0 else 0, 1)
        }
        
        return render_template('tracker.html', qrs=qrs, analytics=analytics, 
                               amounts=distinct_amounts, statuses=distinct_statuses, bags=distinct_bags)

    @app.route('/bags/<bag_id>')
    def bag_detail(bag_id):
        bag = Bag.query.get_or_404(bag_id)
        qrs = QRCode.query.filter_by(bag_id=bag_id).order_by(QRCode.qr_id).all()
        return render_template('bag_detail.html', bag=bag, qrs=qrs)

    @app.route('/health')
    def health_check():
        return jsonify({"status": "healthy"}), 200

    return app

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, host='0.0.0.0')
