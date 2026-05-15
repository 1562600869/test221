#!/usr/bin/env python3
import sqlite3
import json
import hashlib
import uuid
import os
import re
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlparse

REQUIRE_MODERATION = True
SESSION_TIMEOUT = 3600 * 24
sessions = {}

def get_db():
    conn = sqlite3.connect('forum.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            email TEXT,
            avatar TEXT,
            points INTEGER DEFAULT 0,
            is_admin INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS boards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            icon TEXT,
            sort_order INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            board_id INTEGER,
            user_id INTEGER,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            is_top INTEGER DEFAULT 0,
            is_essence INTEGER DEFAULT 0,
            is_approved INTEGER DEFAULT 1,
            view_count INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (board_id) REFERENCES boards(id),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER,
            user_id INTEGER,
            parent_id INTEGER DEFAULT 0,
            level INTEGER DEFAULT 1,
            content TEXT NOT NULL,
            like_count INTEGER DEFAULT 0,
            is_approved INTEGER DEFAULT 1,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (post_id) REFERENCES posts(id),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS likes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            comment_id INTEGER,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, comment_id)
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            post_id INTEGER,
            comment_id INTEGER,
            reason TEXT NOT NULL,
            status INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS blocks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            blocked_user_id INTEGER,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, blocked_user_id)
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS edit_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER,
            user_id INTEGER,
            old_title TEXT,
            old_content TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    try:
        c.execute('CREATE VIRTUAL TABLE IF NOT EXISTS fts_posts USING fts5(title, content, post_id)')
        c.execute('CREATE VIRTUAL TABLE IF NOT EXISTS fts_comments USING fts5(content, comment_id)')
    except:
        pass
    
    c.execute("SELECT COUNT(*) as count FROM users WHERE is_admin = 1")
    if c.fetchone()['count'] == 0:
        password = hashlib.sha256('admin123'.encode()).hexdigest()
        c.execute("INSERT INTO users (username, password, is_admin) VALUES (?, ?, ?)", ('admin', password, 1))
    
    c.execute("SELECT COUNT(*) as count FROM boards")
    if c.fetchone()['count'] == 0:
        default_boards = [
            ('技术讨论', '分享编程技术、架构设计等话题', '💻'),
            ('生活闲聊', '聊聊生活中的趣事', '🌟'),
            ('问答求助', '有问题来这里提问', '❓'),
            ('资源分享', '分享有用的资源和工具', '📦')
        ]
        for i, (name, desc, icon) in enumerate(default_boards):
            c.execute("INSERT INTO boards (name, description, icon, sort_order) VALUES (?, ?, ?, ?)",
                     (name, desc, icon, i))
    
    conn.commit()
    conn.close()

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def create_session(user_id):
    session_id = str(uuid.uuid4())
    sessions[session_id] = {
        'user_id': user_id,
        'expires': datetime.now() + timedelta(seconds=SESSION_TIMEOUT)
    }
    return session_id

def get_user_from_session(headers):
    cookie = headers.get('Cookie', '')
    session_id = None
    for part in cookie.split(';'):
        if 'session_id=' in part:
            session_id = part.split('=')[1].strip()
            break
    
    if not session_id or session_id not in sessions:
        return None
    
    session = sessions[session_id]
    if session['expires'] < datetime.now():
        del sessions[session_id]
        return None
    
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],))
    user = c.fetchone()
    conn.close()
    return dict(user) if user else None

def dict_factory(row):
    return dict(row) if row else None

class ForumHandler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Cookie')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode())
    
    def send_file(self, filepath):
        if not os.path.exists(filepath):
            self.send_response(404)
            self.end_headers()
            return
        
        content_type = 'text/html'
        if filepath.endswith('.css'):
            content_type = 'text/css'
        elif filepath.endswith('.js'):
            content_type = 'application/javascript'
        
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.end_headers()
        with open(filepath, 'rb') as f:
            self.wfile.write(f.read())
    
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Cookie')
        self.end_headers()
    
    def get_post_data(self):
        content_length = int(self.headers.get('Content-Length', 0))
        return json.loads(self.rfile.read(content_length).decode()) if content_length else {}
    
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        
        if path == '/' or path == '':
            self.send_file('static/index.html')
            return
        
        if path.startswith('/static/'):
            self.send_file(path[1:])
            return
        
        if path.startswith('/api/'):
            self.handle_api_get(path, parsed.query)
            return
        
        self.send_file('static/index.html')
    
    def handle_api_get(self, path, query):
        user = get_user_from_session(self.headers)
        params = parse_qs(query)
        
        conn = get_db()
        c = conn.cursor()
        
        try:
            if path == '/api/boards':
                c.execute("SELECT * FROM boards ORDER BY sort_order")
                boards = [dict(row) for row in c.fetchall()]
                self.send_json(boards)
            
            elif path == '/api/posts':
                board_id = params.get('board_id', [None])[0]
                page = int(params.get('page', [1])[0])
                per_page = 20
                offset = (page - 1) * per_page
                
                user_id = user['id'] if user else None
                
                base_query = """
                    SELECT p.*, u.username, b.name as board_name,
                           (SELECT COUNT(*) FROM comments c WHERE c.post_id = p.id AND c.is_approved = 1) as comment_count
                    FROM posts p
                    JOIN users u ON p.user_id = u.id
                    JOIN boards b ON p.board_id = b.id
                """
                
                if user_id:
                    base_query += " LEFT JOIN blocks bl ON bl.user_id = ? AND bl.blocked_user_id = p.user_id"
                
                base_query += " WHERE p.is_approved = 1"
                
                if user_id:
                    base_query += " AND bl.id IS NULL"
                
                if board_id:
                    base_query += " AND p.board_id = ?"
                
                base_query += " ORDER BY p.is_top DESC, p.created_at DESC LIMIT ? OFFSET ?"
                
                query_params = []
                if user_id:
                    query_params.append(user_id)
                if board_id:
                    query_params.append(board_id)
                query_params.extend([per_page, offset])
                
                c.execute(base_query, query_params)
                posts = [dict(row) for row in c.fetchall()]
                self.send_json(posts)
            
            elif path.startswith('/api/posts/'):
                post_id = path.split('/')[-1]
                c.execute("UPDATE posts SET view_count = view_count + 1 WHERE id = ?", (post_id,))
                
                c.execute("""
                    SELECT p.*, u.username, b.name as board_name
                    FROM posts p
                    JOIN users u ON p.user_id = u.id
                    JOIN boards b ON p.board_id = b.id
                    WHERE p.id = ?
                """, (post_id,))
                post = c.fetchone()
                
                if post and post['is_approved'] == 0 and (not user or not user['is_admin']):
                    self.send_json({'error': 'Post not approved'}, 403)
                    return
                
                c.execute("""
                    SELECT e.*, u.username
                    FROM edit_history e
                    JOIN users u ON e.user_id = u.id
                    WHERE e.post_id = ?
                    ORDER BY e.created_at DESC
                """, (post_id,))
                history = [dict(row) for row in c.fetchall()]
                
                result = dict(post) if post else None
                if result:
                    result['edit_history'] = history
                self.send_json(result)
            
            elif path.startswith('/api/comments/'):
                post_id = path.split('/')[-1]
                
                user_id = user['id'] if user else None
                
                base_query = """
                    SELECT c.*, u.username
                    FROM comments c
                    JOIN users u ON c.user_id = u.id
                """
                
                if user_id:
                    base_query += " LEFT JOIN blocks bl ON bl.user_id = ? AND bl.blocked_user_id = c.user_id"
                
                base_query += " WHERE c.post_id = ? AND c.is_approved = 1"
                
                if user_id:
                    base_query += " AND bl.id IS NULL"
                
                base_query += " ORDER BY c.created_at"
                
                if user_id:
                    c.execute(base_query, [user_id, post_id])
                else:
                    c.execute(base_query, (post_id,))
                
                comments = [dict(row) for row in c.fetchall()]
                
                comment_map = {c['id']: {**c, 'replies': []} for c in comments}
                root_comments = []
                
                for comment in comments:
                    if comment['parent_id'] == 0:
                        root_comments.append(comment_map[comment['id']])
                    elif comment['parent_id'] in comment_map:
                        comment_map[comment['parent_id']]['replies'].append(comment_map[comment['id']])
                
                self.send_json(root_comments)
            
            elif path == '/api/search':
                q = params.get('q', [''])[0]
                if not q:
                    self.send_json([])
                    return
                
                user_id = user['id'] if user else None
                
                post_query = """
                    SELECT p.*, u.username, b.name as board_name
                    FROM fts_posts f
                    JOIN posts p ON f.post_id = p.id
                    JOIN users u ON p.user_id = u.id
                    JOIN boards b ON p.board_id = b.id
                """
                
                if user_id:
                    post_query += " LEFT JOIN blocks bl ON bl.user_id = ? AND bl.blocked_user_id = p.user_id"
                
                post_query += " WHERE fts_posts MATCH ? AND p.is_approved = 1"
                
                if user_id:
                    post_query += " AND bl.id IS NULL"
                
                post_query += " ORDER BY rank LIMIT 50"
                
                if user_id:
                    c.execute(post_query, [user_id, q])
                else:
                    c.execute(post_query, (q,))
                posts = [dict(row) for row in c.fetchall()]
                
                comment_query = """
                    SELECT c.*, u.username, p.title as post_title
                    FROM fts_comments f
                    JOIN comments c ON f.comment_id = c.id
                    JOIN users u ON c.user_id = u.id
                    JOIN posts p ON c.post_id = p.id
                """
                
                if user_id:
                    comment_query += " LEFT JOIN blocks bl ON bl.user_id = ? AND bl.blocked_user_id = c.user_id"
                
                comment_query += " WHERE fts_comments MATCH ? AND c.is_approved = 1"
                
                if user_id:
                    comment_query += " AND bl.id IS NULL"
                
                comment_query += " ORDER BY rank LIMIT 50"
                
                if user_id:
                    c.execute(comment_query, [user_id, q])
                else:
                    c.execute(comment_query, (q,))
                comments = [dict(row) for row in c.fetchall()]
                
                self.send_json({'posts': posts, 'comments': comments})
            
            elif path == '/api/user':
                if not user:
                    self.send_json({'error': 'Not logged in'}, 401)
                    return
                self.send_json(user)
            
            elif path == '/api/admin/moderate':
                if not user or not user['is_admin']:
                    self.send_json({'error': 'Forbidden'}, 403)
                    return
                
                c.execute("""
                    SELECT p.*, u.username, 'post' as type
                    FROM posts p JOIN users u ON p.user_id = u.id
                    WHERE p.is_approved = 0
                    UNION ALL
                    SELECT c.id, c.post_id, c.user_id, c.content, c.created_at,
                           u.username, 'comment' as type
                    FROM comments c JOIN users u ON c.user_id = u.id
                    WHERE c.is_approved = 0
                    ORDER BY created_at DESC
                """)
                items = [dict(row) for row in c.fetchall()]
                self.send_json(items)
            
            elif path == '/api/admin/reports':
                if not user or not user['is_admin']:
                    self.send_json({'error': 'Forbidden'}, 403)
                    return
                
                c.execute("""
                    SELECT r.*, u.username, p.title as post_title
                    FROM reports r
                    JOIN users u ON r.user_id = u.id
                    LEFT JOIN posts p ON r.post_id = p.id
                    ORDER BY r.created_at DESC
                """)
                reports = [dict(row) for row in c.fetchall()]
                self.send_json(reports)
            
            else:
                self.send_json({'error': 'Not found'}, 404)
        
        except Exception as e:
            print(e)
            self.send_json({'error': str(e)}, 500)
        finally:
            conn.close()
    
    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        
        if path.startswith('/api/'):
            self.handle_api_post(path)
        else:
            self.send_json({'error': 'Not found'}, 404)
    
    def handle_api_post(self, path):
        user = get_user_from_session(self.headers)
        data = self.get_post_data()
        conn = get_db()
        c = conn.cursor()
        
        try:
            if path == '/api/auth/register':
                username = data.get('username')
                password = data.get('password')
                
                if not username or not password:
                    self.send_json({'error': 'Username and password required'}, 400)
                    return
                
                try:
                    hashed_pw = hash_password(password)
                    c.execute("INSERT INTO users (username, password) VALUES (?, ?)",
                             (username, hashed_pw))
                    conn.commit()
                    self.send_json({'success': True})
                except sqlite3.IntegrityError:
                    self.send_json({'error': 'Username already exists'}, 400)
            
            elif path == '/api/auth/login':
                username = data.get('username')
                password = data.get('password')
                
                c.execute("SELECT * FROM users WHERE username = ?", (username,))
                db_user = c.fetchone()
                
                if not db_user or db_user['password'] != hash_password(password):
                    self.send_json({'error': 'Invalid credentials'}, 401)
                    return
                
                session_id = create_session(db_user['id'])
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Set-Cookie', f'session_id={session_id}; Path=/; Max-Age={SESSION_TIMEOUT}')
                self.end_headers()
                self.wfile.write(json.dumps({'success': True, 'user': dict(db_user)}).encode())
            
            elif path == '/api/auth/logout':
                cookie = self.headers.get('Cookie', '')
                session_id = None
                for part in cookie.split(';'):
                    if 'session_id=' in part:
                        session_id = part.split('=')[1].strip()
                        break
                if session_id in sessions:
                    del sessions[session_id]
                self.send_json({'success': True})
            
            elif path == '/api/posts':
                if not user:
                    self.send_json({'error': 'Not logged in'}, 401)
                    return
                
                title = data.get('title')
                content = data.get('content')
                board_id = data.get('board_id')
                
                if not title or not content or not board_id:
                    self.send_json({'error': 'Missing fields'}, 400)
                    return
                
                is_approved = 0 if REQUIRE_MODERATION else 1
                
                try:
                    c.execute("BEGIN")
                    
                    c.execute("""
                        INSERT INTO posts (board_id, user_id, title, content, is_approved)
                        VALUES (?, ?, ?, ?, ?)
                    """, (board_id, user['id'], title, content, is_approved))
                    post_id = c.lastrowid
                    
                    c.execute("INSERT INTO fts_posts (title, content, post_id) VALUES (?, ?, ?)",
                             (title, content, post_id))
                    
                    if is_approved:
                        c.execute("UPDATE users SET points = points + 5 WHERE id = ?", (user['id'],))
                    
                    c.execute("COMMIT")
                    self.send_json({'success': True, 'post_id': post_id, 'needs_moderation': REQUIRE_MODERATION})
                except Exception as e:
                    c.execute("ROLLBACK")
                    raise e
            
            elif path == '/api/comments':
                if not user:
                    self.send_json({'error': 'Not logged in'}, 401)
                    return
                
                post_id = data.get('post_id')
                content = data.get('content')
                parent_id = data.get('parent_id', 0)
                level = data.get('level', 1)
                
                if level > 3:
                    self.send_json({'error': 'Max nesting level is 3'}, 400)
                    return
                
                is_approved = 0 if REQUIRE_MODERATION else 1
                
                c.execute("""
                    INSERT INTO comments (post_id, user_id, parent_id, level, content, is_approved)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (post_id, user['id'], parent_id, level, content, is_approved))
                comment_id = c.lastrowid
                
                c.execute("INSERT INTO fts_comments (content, comment_id) VALUES (?, ?)",
                         (content, comment_id))
                
                if is_approved:
                    c.execute("UPDATE users SET points = points + 2 WHERE id = ?", (user['id'],))
                
                conn.commit()
                self.send_json({'success': True, 'needs_moderation': REQUIRE_MODERATION})
            
            elif path == '/api/likes':
                if not user:
                    self.send_json({'error': 'Not logged in'}, 401)
                    return
                
                comment_id = data.get('comment_id')
                
                try:
                    c.execute("INSERT INTO likes (user_id, comment_id) VALUES (?, ?)",
                             (user['id'], comment_id))
                    c.execute("UPDATE comments SET like_count = like_count + 1 WHERE id = ?",
                             (comment_id,))
                    
                    c.execute("SELECT user_id FROM comments WHERE id = ?", (comment_id,))
                    comment_user = c.fetchone()
                    if comment_user:
                        c.execute("UPDATE users SET points = points + 1 WHERE id = ?",
                                 (comment_user['user_id'],))
                    
                    conn.commit()
                except sqlite3.IntegrityError:
                    pass
                
                self.send_json({'success': True})
            
            elif path == '/api/reports':
                if not user:
                    self.send_json({'error': 'Not logged in'}, 401)
                    return
                
                post_id = data.get('post_id')
                comment_id = data.get('comment_id')
                reason = data.get('reason')
                
                c.execute("""
                    INSERT INTO reports (user_id, post_id, comment_id, reason)
                    VALUES (?, ?, ?, ?)
                """, (user['id'], post_id, comment_id, reason))
                conn.commit()
                self.send_json({'success': True})
            
            elif path == '/api/blocks':
                if not user:
                    self.send_json({'error': 'Not logged in'}, 401)
                    return
                
                blocked_user_id = data.get('blocked_user_id')
                
                try:
                    c.execute("INSERT INTO blocks (user_id, blocked_user_id) VALUES (?, ?)",
                             (user['id'], blocked_user_id))
                    conn.commit()
                except sqlite3.IntegrityError:
                    pass
                
                self.send_json({'success': True})
            
            elif path == '/api/boards':
                if not user or not user['is_admin']:
                    self.send_json({'error': 'Forbidden'}, 403)
                    return
                
                name = data.get('name')
                description = data.get('description', '')
                icon = data.get('icon', '')
                
                c.execute("INSERT INTO boards (name, description, icon) VALUES (?, ?, ?)",
                         (name, description, icon))
                conn.commit()
                self.send_json({'success': True})
            
            elif path == '/api/admin/approve':
                if not user or not user['is_admin']:
                    self.send_json({'error': 'Forbidden'}, 403)
                    return
                
                item_type = data.get('type')
                item_id = data.get('id')
                
                if item_type == 'post':
                    c.execute("UPDATE posts SET is_approved = 1 WHERE id = ?", (item_id,))
                    c.execute("SELECT user_id FROM posts WHERE id = ?", (item_id,))
                    post = c.fetchone()
                    if post:
                        c.execute("UPDATE users SET points = points + 5 WHERE id = ?", (post['user_id'],))
                elif item_type == 'comment':
                    c.execute("UPDATE comments SET is_approved = 1 WHERE id = ?", (item_id,))
                    c.execute("SELECT user_id FROM comments WHERE id = ?", (item_id,))
                    comment = c.fetchone()
                    if comment:
                        c.execute("UPDATE users SET points = points + 2 WHERE id = ?", (comment['user_id'],))
                
                conn.commit()
                self.send_json({'success': True})
            
            elif path.startswith('/api/posts/') and path.endswith('/top'):
                if not user or not user['is_admin']:
                    self.send_json({'error': 'Forbidden'}, 403)
                    return
                
                post_id = path.split('/')[-2]
                c.execute("UPDATE posts SET is_top = 1 - is_top WHERE id = ?", (post_id,))
                conn.commit()
                self.send_json({'success': True})
            
            elif path.startswith('/api/posts/') and path.endswith('/essence'):
                if not user or not user['is_admin']:
                    self.send_json({'error': 'Forbidden'}, 403)
                    return
                
                post_id = path.split('/')[-2]
                c.execute("UPDATE posts SET is_essence = 1 - is_essence WHERE id = ?", (post_id,))
                conn.commit()
                self.send_json({'success': True})
            
            else:
                self.send_json({'error': 'Not found'}, 404)
        
        except Exception as e:
            print(e)
            self.send_json({'error': str(e)}, 500)
        finally:
            conn.close()
    
    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path
        
        if path.startswith('/api/posts/'):
            self.handle_put_post(path)
        else:
            self.send_json({'error': 'Not found'}, 404)
    
    def handle_put_post(self, path):
        user = get_user_from_session(self.headers)
        if not user:
            self.send_json({'error': 'Not logged in'}, 401)
            return
        
        post_id = path.split('/')[-1]
        data = self.get_post_data()
        
        conn = get_db()
        c = conn.cursor()
        
        try:
            c.execute("SELECT * FROM posts WHERE id = ?", (post_id,))
            post = c.fetchone()
            
            if not post:
                self.send_json({'error': 'Not found'}, 404)
                return
            
            if post['user_id'] != user['id']:
                self.send_json({'error': 'Forbidden'}, 403)
                return
            
            created_at = datetime.fromisoformat(post['created_at'].replace('Z', '+00:00'))
            if datetime.now() - created_at > timedelta(hours=24):
                self.send_json({'error': 'Cannot edit after 24 hours'}, 400)
                return
            
            c.execute("""
                INSERT INTO edit_history (post_id, user_id, old_title, old_content)
                VALUES (?, ?, ?, ?)
            """, (post_id, user['id'], post['title'], post['content']))
            
            c.execute("""
                UPDATE posts SET title = ?, content = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (data.get('title', post['title']), data.get('content', post['content']), post_id))
            
            conn.commit()
            self.send_json({'success': True})
        
        except Exception as e:
            self.send_json({'error': str(e)}, 500)
        finally:
            conn.close()
    
    def log_message(self, format, *args):
        pass

if __name__ == '__main__':
    init_db()
    print('Starting server on http://localhost:8000')
    print('Default admin: admin / admin123')
    HTTPServer(('localhost', 8000), ForumHandler).serve_forever()
