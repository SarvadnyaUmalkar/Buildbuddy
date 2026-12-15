"""BuildBuddy - Main Application Entry Point"""
import os
import sys
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
NEW_SUBDIR = os.path.join(BASE_DIR, 'new')

# Ensure local modules (db, middleware, routes) are discoverable on Render/Linux
for path in (BASE_DIR, NEW_SUBDIR):
    if os.path.isdir(path) and path not in sys.path:
        sys.path.insert(0, path)

load_dotenv(os.path.join(BASE_DIR, '.env'))


def validate_gemini_config():
    """Fail fast at startup if GEMINI_API_KEY is missing or unconfigured."""
    api_key = os.getenv('GEMINI_API_KEY', '').strip()
    if not api_key or api_key == 'your-gemini-api-key-here':
        raise RuntimeError(
            'GEMINI_API_KEY is missing! '
            'Please set a valid GEMINI_API_KEY in .env or Render Environment Variables before starting BuildBuddy.'
        )


validate_gemini_config()

from flask import Flask, send_from_directory, request
from db import init_db
from routes.auth import auth_bp
from routes.profile import profile_bp
from routes.projects import projects_bp
from routes.hackathons import hackathons_bp
from routes.ai import ai_bp
from routes.admin import admin_bp
from routes.mentor import mentor_bp
from routes.workspace_tools import workspace_tools_bp

STATIC_DIR = os.path.join(BASE_DIR, 'static')
if not os.path.isdir(STATIC_DIR) and os.path.isdir(os.path.join(NEW_SUBDIR, 'static')):
    STATIC_DIR = os.path.join(NEW_SUBDIR, 'static')

app = Flask(__name__, static_folder=STATIC_DIR, static_url_path='')
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key')


@app.after_request
def add_cors_headers(response):
    """Add CORS headers for local development and API access."""
    origin = request.headers.get('Origin', '*')
    response.headers['Access-Control-Allow-Origin'] = origin
    response.headers['Access-Control-Allow-Credentials'] = 'true'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS'
    return response


# Register blueprints
app.register_blueprint(auth_bp, url_prefix='/api/auth')
app.register_blueprint(profile_bp, url_prefix='/api/profile')
app.register_blueprint(projects_bp, url_prefix='/api/projects')
app.register_blueprint(hackathons_bp, url_prefix='/api/hackathons')
app.register_blueprint(ai_bp, url_prefix='/api/ai')
app.register_blueprint(admin_bp, url_prefix='/api/admin')
app.register_blueprint(mentor_bp, url_prefix='/api/mentors')
app.register_blueprint(workspace_tools_bp, url_prefix='/api/workspace')

# Initialize database
init_db()


@app.route('/')
def serve_index():
    return send_from_directory(app.static_folder, 'index.html')


@app.route('/<path:path>')
def serve_static(path):
    file_path = os.path.join(app.static_folder, path)
    if os.path.isfile(file_path):
        return send_from_directory(app.static_folder, path)
    return send_from_directory(app.static_folder, 'index.html')


if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    debug_mode = os.getenv('FLASK_DEBUG', 'false').lower() == 'true'
    app.run(debug=debug_mode, port=port, host='0.0.0.0')
