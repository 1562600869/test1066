from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import json
import database
from datetime import datetime

PORT = 6273

class RequestHandler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        if path == '/' or path == '/index.html':
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            with open('index.html', 'r', encoding='utf-8') as f:
                self.wfile.write(f.read().encode('utf-8'))
            return

        if path == '/api/formulas':
            active_only = params.get('active_only', ['false'])[0] == 'true'
            formulas = database.get_formulas(active_only=active_only)
            self.send_json({'success': True, 'data': formulas})
            return

        if path == '/api/formulas/stats':
            formula_id = int(params.get('formula_id', [0])[0])
            if formula_id:
                stats = database.get_formula_batch_stats(formula_id)
                self.send_json({'success': True, 'data': stats})
            return

        if path == '/api/batches':
            formula_id = params.get('formula_id', [None])[0]
            if formula_id:
                batches = database.get_batches(int(formula_id))
            else:
                batches = database.get_batches()
            self.send_json({'success': True, 'data': batches})
            return

        if path == '/api/batches/remaining':
            batch_id = int(params.get('batch_id', [0])[0])
            remaining = database.get_batch_remaining(batch_id)
            self.send_json({'success': True, 'data': {'remaining': remaining}})
            return

        if path == '/api/shipments':
            batch_id = params.get('batch_id', [None])[0]
            if batch_id:
                shipments = database.get_shipments(int(batch_id))
            else:
                shipments = database.get_shipments()
            self.send_json({'success': True, 'data': shipments})
            return

        if path == '/api/summary/monthly':
            now = datetime.now()
            year = int(params.get('year', [now.year])[0])
            month = int(params.get('month', [now.month])[0])
            summary = database.get_monthly_channel_summary(year, month)
            self.send_json({'success': True, 'data': summary})
            return

        self.send_json({'success': False, 'error': 'Not found'}, 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode('utf-8')
        data = json.loads(body) if body else {}

        if path == '/api/formulas':
            formula_id = database.add_formula(
                data['name'],
                data['base_wax'],
                data['container_type'],
                data['fragrances']
            )
            self.send_json({'success': True, 'data': {'id': formula_id}})
            return

        if path == '/api/batches':
            success, result = database.add_batch(
                data['formula_id'],
                data['quantity'],
                data['production_date']
            )
            if success:
                self.send_json({'success': True, 'data': {'id': result}})
            else:
                self.send_json({'success': False, 'error': result})
            return

        if path == '/api/shipments':
            success, result = database.add_shipment(
                data['batch_id'],
                data['channel'],
                data['quantity'],
                data['unit_price'],
                data['shipment_date']
            )
            if success:
                self.send_json({'success': True, 'data': {'id': result}})
            else:
                self.send_json({'success': False, 'error': result})
            return

        self.send_json({'success': False, 'error': 'Not found'}, 404)

    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path

        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode('utf-8')
        data = json.loads(body) if body else {}

        if path == '/api/formulas/status':
            database.update_formula_status(data['formula_id'], data['active'])
            self.send_json({'success': True})
            return

        self.send_json({'success': False, 'error': 'Not found'}, 404)

    def log_message(self, format, *args):
        pass

if __name__ == '__main__':
    database.init_db()
    server = HTTPServer(('localhost', PORT), RequestHandler)
    print(f'服务器已启动: http://localhost:{PORT}')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n服务器已停止')
        server.server_close()
