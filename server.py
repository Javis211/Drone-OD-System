#!/usr/bin/env python3
import cgi
import json
import mimetypes
import random
import shutil
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / 'data'
UPLOAD_DIR = ROOT / 'uploads'

DATA_FILES = {
    'tasks': [],
    'images': [],
    'algorithms': [
        {
            'id': 'algo-hq-1',
            'name': 'SkyVision-HQ',
            'modelType': '高精度检测',
            'precision': 'high',
            'speed': 'medium',
            'device': 'cloud',
            'sceneTags': ['高空遥感', '复杂光照'],
            'description': '适用于大范围巡检，检测精度优先。',
            'createdAt': '2026-03-03T00:00:00'
        },
        {
            'id': 'algo-rt-1',
            'name': 'EdgeLite-RT',
            'modelType': '轻量化检测',
            'precision': 'medium',
            'speed': 'high',
            'device': 'uav',
            'sceneTags': ['低空实时巡检'],
            'description': '适用于低延迟、边缘端实时检测。',
            'createdAt': '2026-03-03T00:00:00'
        },
        {
            'id': 'algo-fusion-1',
            'name': 'Fusion-IRVIS',
            'modelType': '多模态融合',
            'precision': 'high',
            'speed': 'medium',
            'device': 'ground',
            'sceneTags': ['复杂光照', '夜间应急'],
            'description': '可见光+红外融合，适应复杂环境。',
            'createdAt': '2026-03-03T00:00:00'
        }
    ],
    'results': [],
    'community_posts': [],
    'account': {
        'username': 'demo_user',
        'email': 'demo@example.com',
        'phone': '',
        'organization': 'ODsystem Team',
        'bio': '无人机目标检测平台测试账号'
    },
    'current_algorithm': {
        'algorithmId': 'algo-hq-1',
        'reason': '默认高精度模型',
        'updatedAt': '2026-03-03T00:00:00'
    }
}

ALLOWED_IMAGE_SUFFIX = {'.jpg', '.jpeg', '.png', '.bmp', '.webp', '.tif', '.tiff'}


def ensure_data_files():
    DATA_DIR.mkdir(exist_ok=True)
    UPLOAD_DIR.mkdir(exist_ok=True)
    for name, default in DATA_FILES.items():
        file_path = DATA_DIR / f'{name}.json'
        if not file_path.exists():
            with file_path.open('w', encoding='utf-8') as f:
                json.dump(default, f, ensure_ascii=False, indent=2)


def load_data(name):
    file_path = DATA_DIR / f'{name}.json'
    with file_path.open('r', encoding='utf-8') as f:
        return json.load(f)


def save_data(name, payload):
    file_path = DATA_DIR / f'{name}.json'
    with file_path.open('w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def now_iso():
    return datetime.now().isoformat(timespec='seconds')


def parse_targets(targets_text):
    if not targets_text:
        return ['car', 'person', 'building']
    return [item.strip() for item in targets_text.replace('，', ',').split(',') if item.strip()]


def pick_algorithm(algorithms, scene, resolution, target_density, compute, realtime):
    if not algorithms:
        return None, '无可用算法'

    best_algo = None
    best_score = -1
    best_reason = '按默认规则选择。'

    for algo in algorithms:
        score = 0
        reasons = []
        scene_tags = algo.get('sceneTags', [])
        speed = algo.get('speed', 'medium')
        precision = algo.get('precision', 'medium')
        device = algo.get('device', '')

        if scene and scene in scene_tags:
            score += 3
            reasons.append('场景匹配')
        if resolution == 'high' and precision == 'high':
            score += 2
            reasons.append('高分辨率优先高精度')
        if target_density == 'high' and precision in {'high', 'medium'}:
            score += 1
            reasons.append('目标密度高需更稳健模型')
        if compute == 'low' and device in {'uav', 'ground'}:
            score += 2
            reasons.append('算力受限优先边缘侧算法')
        if realtime == 'strict' and speed == 'high':
            score += 3
            reasons.append('实时性要求高')
        if realtime == 'normal' and speed in {'high', 'medium'}:
            score += 1

        if score > best_score:
            best_score = score
            best_algo = algo
            best_reason = '；'.join(reasons) if reasons else '按综合评分选中。'

    return best_algo, best_reason


def simulate_detection(task, image, algorithm):
    classes = parse_targets(task.get('targets', ''))
    count = random.randint(1, min(6, max(2, len(classes) + 1)))
    detections = []

    for _ in range(count):
        x = round(random.uniform(0.02, 0.7), 3)
        y = round(random.uniform(0.02, 0.7), 3)
        w = round(random.uniform(0.1, 0.3), 3)
        h = round(random.uniform(0.1, 0.28), 3)
        confidence = round(random.uniform(0.62, 0.98), 3)
        detections.append({
            'label': random.choice(classes),
            'confidence': confidence,
            'bbox': {'x': x, 'y': y, 'w': w, 'h': h}
        })

    avg_conf = round(sum(d['confidence'] for d in detections) / len(detections), 3)
    return {
        'id': f'res-{uuid4().hex[:8]}',
        'taskId': task['id'],
        'taskName': task['name'],
        'imageId': image['id'],
        'imageUrl': image['fileUrl'],
        'algorithmId': algorithm['id'],
        'algorithmName': algorithm['name'],
        'detections': detections,
        'targetCount': len(detections),
        'avgConfidence': avg_conf,
        'createdAt': now_iso()
    }


class ODSRequestHandler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):
        return

    def _send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def _send_text(self, status, text):
        body = text.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self):
        length = int(self.headers.get('Content-Length', 0))
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode('utf-8')
        return json.loads(raw)

    def _safe_static_path(self, path):
        decoded = unquote(path)
        rel = decoded.lstrip('/')
        if not rel:
            rel = 'index.html'
        target = (ROOT / rel).resolve()
        if ROOT != target and ROOT not in target.parents:
            return None
        return target

    def _serve_file(self, path_obj):
        if not path_obj.exists() or not path_obj.is_file():
            self._send_text(404, 'Not Found')
            return

        mime, _ = mimetypes.guess_type(str(path_obj))
        if not mime:
            mime = 'application/octet-stream'
        data = path_obj.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', f'{mime}; charset=utf-8' if mime.startswith('text/') else mime)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET,POST,PUT,OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.send_header('Content-Length', '0')
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path == '/api/status':
            tasks = load_data('tasks')
            images = load_data('images')
            algorithms = load_data('algorithms')
            results = load_data('results')
            current = load_data('current_algorithm')
            payload = {
                'tasks': len(tasks),
                'images': len(images),
                'algorithms': len(algorithms),
                'results': len(results),
                'currentAlgorithm': current,
                'serverTime': now_iso()
            }
            self._send_json(200, payload)
            return

        if path == '/api/tasks':
            self._send_json(200, load_data('tasks'))
            return

        if path == '/api/images':
            images = load_data('images')
            task_id = query.get('taskId', [''])[0]
            if task_id:
                images = [img for img in images if img.get('taskId') == task_id]
            self._send_json(200, images)
            return

        if path == '/api/algorithms':
            self._send_json(200, load_data('algorithms'))
            return

        if path == '/api/algorithms/current':
            self._send_json(200, load_data('current_algorithm'))
            return

        if path == '/api/results':
            results = load_data('results')
            task_id = query.get('taskId', [''])[0]
            if task_id:
                results = [r for r in results if r.get('taskId') == task_id]
            self._send_json(200, list(reversed(results)))
            return

        if path == '/api/account':
            self._send_json(200, load_data('account'))
            return

        if path == '/api/community/posts':
            posts = load_data('community_posts')
            self._send_json(200, list(reversed(posts)))
            return

        static_target = self._safe_static_path(path)
        if static_target is None:
            self._send_text(403, 'Forbidden')
            return
        self._serve_file(static_target)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == '/api/tasks':
            try:
                payload = self._read_json_body()
                name = (payload.get('name') or '').strip()
                scene = (payload.get('scene') or '').strip()
                task_type = (payload.get('taskType') or '').strip()
                targets = (payload.get('targets') or '').strip()
                process_mode = (payload.get('processMode') or '').strip()
                if not name:
                    self._send_json(400, {'error': '任务名称不能为空'})
                    return

                tasks = load_data('tasks')
                task = {
                    'id': f'task-{uuid4().hex[:8]}',
                    'name': name,
                    'scene': scene,
                    'taskType': task_type,
                    'targets': targets,
                    'processMode': process_mode,
                    'description': (payload.get('description') or '').strip(),
                    'createdAt': now_iso()
                }
                tasks.append(task)
                save_data('tasks', tasks)
                self._send_json(201, task)
            except Exception as exc:
                self._send_json(500, {'error': f'创建任务失败: {exc}'})
            return

        if path == '/api/images':
            try:
                form = cgi.FieldStorage(
                    fp=self.rfile,
                    headers=self.headers,
                    environ={
                        'REQUEST_METHOD': 'POST',
                        'CONTENT_TYPE': self.headers.get('Content-Type', ''),
                    }
                )

                task_id = form.getvalue('taskId', '').strip()
                source_type = form.getvalue('sourceType', '可见光').strip()
                if 'imageFile' not in form:
                    self._send_json(400, {'error': '缺少图像文件'})
                    return

                file_item = form['imageFile']
                if not getattr(file_item, 'filename', None):
                    self._send_json(400, {'error': '未选择图像文件'})
                    return

                original_name = Path(file_item.filename).name
                suffix = Path(original_name).suffix.lower()
                if suffix and suffix not in ALLOWED_IMAGE_SUFFIX:
                    self._send_json(400, {'error': '图像格式不支持'})
                    return

                image_id = f'img-{uuid4().hex[:8]}'
                save_name = f'{image_id}_{original_name}'
                save_path = UPLOAD_DIR / save_name
                with save_path.open('wb') as f:
                    shutil.copyfileobj(file_item.file, f)

                image_info = {
                    'id': image_id,
                    'taskId': task_id,
                    'sourceType': source_type,
                    'fileName': save_name,
                    'originalName': original_name,
                    'fileUrl': f'/uploads/{save_name}',
                    'size': save_path.stat().st_size,
                    'createdAt': now_iso()
                }

                images = load_data('images')
                images.append(image_info)
                save_data('images', images)
                self._send_json(201, image_info)
            except Exception as exc:
                self._send_json(500, {'error': f'上传图像失败: {exc}'})
            return

        if path == '/api/algorithms':
            try:
                payload = self._read_json_body()
                name = (payload.get('name') or '').strip()
                if not name:
                    self._send_json(400, {'error': '算法名称不能为空'})
                    return

                algorithms = load_data('algorithms')
                algo = {
                    'id': f'algo-{uuid4().hex[:8]}',
                    'name': name,
                    'modelType': (payload.get('modelType') or '').strip(),
                    'precision': (payload.get('precision') or 'medium').strip(),
                    'speed': (payload.get('speed') or 'medium').strip(),
                    'device': (payload.get('device') or '').strip(),
                    'sceneTags': payload.get('sceneTags') or [],
                    'description': (payload.get('description') or '').strip(),
                    'createdAt': now_iso()
                }
                algorithms.append(algo)
                save_data('algorithms', algorithms)
                self._send_json(201, algo)
            except Exception as exc:
                self._send_json(500, {'error': f'创建算法失败: {exc}'})
            return

        if path == '/api/algorithms/select':
            try:
                payload = self._read_json_body()
                algorithms = load_data('algorithms')
                selected, reason = pick_algorithm(
                    algorithms,
                    (payload.get('scene') or '').strip(),
                    (payload.get('resolution') or 'normal').strip(),
                    (payload.get('targetDensity') or 'medium').strip(),
                    (payload.get('compute') or 'medium').strip(),
                    (payload.get('realtime') or 'normal').strip(),
                )

                if not selected:
                    self._send_json(404, {'error': '没有可选算法'})
                    return

                current = {
                    'algorithmId': selected['id'],
                    'algorithmName': selected['name'],
                    'reason': reason,
                    'updatedAt': now_iso()
                }
                save_data('current_algorithm', current)
                self._send_json(200, current)
            except Exception as exc:
                self._send_json(500, {'error': f'动态选择失败: {exc}'})
            return

        if path == '/api/results/run':
            try:
                payload = self._read_json_body()
                task_id = (payload.get('taskId') or '').strip()
                image_id = (payload.get('imageId') or '').strip()
                requested_algo_id = (payload.get('algorithmId') or '').strip()

                tasks = load_data('tasks')
                images = load_data('images')
                algorithms = load_data('algorithms')
                current = load_data('current_algorithm')

                task = next((t for t in tasks if t['id'] == task_id), None)
                image = next((i for i in images if i['id'] == image_id), None)
                if not task or not image:
                    self._send_json(400, {'error': '任务或图像不存在'})
                    return

                algo = None
                if requested_algo_id:
                    algo = next((a for a in algorithms if a['id'] == requested_algo_id), None)
                if not algo:
                    curr_id = current.get('algorithmId')
                    algo = next((a for a in algorithms if a['id'] == curr_id), None)
                if not algo and algorithms:
                    algo = algorithms[0]
                if not algo:
                    self._send_json(400, {'error': '没有可用算法'})
                    return

                result = simulate_detection(task, image, algo)
                results = load_data('results')
                results.append(result)
                save_data('results', results)
                self._send_json(201, result)
            except Exception as exc:
                self._send_json(500, {'error': f'生成检测结果失败: {exc}'})
            return

        if path == '/api/community/posts':
            try:
                payload = self._read_json_body()
                title = (payload.get('title') or '').strip()
                content = (payload.get('content') or '').strip()
                if not title or not content:
                    self._send_json(400, {'error': '标题和内容不能为空'})
                    return
                post = {
                    'id': f'post-{uuid4().hex[:8]}',
                    'author': (payload.get('author') or '匿名用户').strip(),
                    'title': title,
                    'content': content,
                    'createdAt': now_iso()
                }
                posts = load_data('community_posts')
                posts.append(post)
                save_data('community_posts', posts)
                self._send_json(201, post)
            except Exception as exc:
                self._send_json(500, {'error': f'发布失败: {exc}'})
            return

        self._send_json(404, {'error': '接口不存在'})

    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == '/api/account':
            try:
                payload = self._read_json_body()
                account = load_data('account')
                for field in ['username', 'email', 'phone', 'organization', 'bio']:
                    if field in payload:
                        account[field] = str(payload[field]).strip()
                save_data('account', account)
                self._send_json(200, account)
            except Exception as exc:
                self._send_json(500, {'error': f'更新账户失败: {exc}'})
            return

        self._send_json(404, {'error': '接口不存在'})


def run_server(host='127.0.0.1', port=8000):
    ensure_data_files()
    server = ThreadingHTTPServer((host, port), ODSRequestHandler)
    print(f'ODsystem server is running at http://{host}:{port}')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    run_server()
