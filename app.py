from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from supabase import create_client, Client
from config import Config
import logging
import uuid
from uuid import uuid4
import os
import mimetypes
from werkzeug.utils import secure_filename

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config.from_object(Config)
app.secret_key = app.config['SECRET_KEY']

# File upload configuration
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'mp4', 'avi', 'mov', 'wmv', 'pdf', 'doc', 'docx'}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
UPLOAD_FOLDER = 'static/uploads'

# Create upload folder if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Initialize Supabase client
try:
    supabase: Client = create_client(Config.SUPABASE_URL, Config.SUPABASE_KEY)
    logger.info("Supabase client initialized successfully")
except Exception as e:
    logger.error(f"Failed to initialize Supabase client: {e}")
    raise

def allowed_file(filename):
    """Check if file extension is allowed."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_file_type(filename):
    """Determine file type based on extension."""
    ext = filename.rsplit('.', 1)[1].lower()
    if ext in ['png', 'jpg', 'jpeg', 'gif']:
        return 'image'
    elif ext in ['mp4', 'avi', 'mov', 'wmv']:
        return 'video'
    else:
        return 'document'

def upload_to_supabase_storage(file, resource_id, user_id):
    """Upload file to Supabase Storage."""
    try:
        # Generate unique filename (object key inside the 'media' bucket)
        filename = secure_filename(file.filename)
        file_ext = filename.rsplit('.', 1)[1].lower()
        object_path = f"{resource_id}/{uuid.uuid4()}.{file_ext}"
        # Read file content from stream
        try:
            file.stream.seek(0)
        except Exception:
            pass
        file_content = file.read()
        
        # Upload bytes to bucket; object path should NOT include the bucket name
        result = supabase.storage.from_('media').upload(object_path, file_content)
        
        if result:
            # Get public URL
            try:
                pub = supabase.storage.from_('media').get_public_url(object_path)
                # supabase-py v2 returns { 'data': { 'publicUrl': '...' } }
                public_url = getattr(pub, 'data', {}).get('publicUrl') if hasattr(pub, 'data') else pub.get('data', {}).get('publicUrl')
            except Exception:
                public_url = f"{Config.SUPABASE_URL}/storage/v1/object/public/media/{object_path}"
            
            return {
                # Store file_path in DB as 'media/<object_path>' so URL = /public/<file_path>
                'file_path': f"media/{object_path}",
                'public_url': public_url,
                'file_name': filename,
                'file_size': len(file_content),
                'mime_type': mimetypes.guess_type(filename)[0] or 'application/octet-stream'
            }
        else:
            return None
    except Exception as e:
        logger.error(f"Error uploading file to Supabase Storage: {e}")
        return None

def fetch_posts():
    try:
        # Fetch all resources
        resources_response = supabase.table('resources').select("*").execute()
        resources = resources_response.data or []

        posts = []
        for resource in resources:
            try:
                # Get latest status update for this resource
                status_response = supabase.table('status_updates').select("*").eq('resource_id', resource['id']).order('created_at', desc=True).limit(1).execute()
                status = status_response.data[0] if status_response.data else None

                # Get upvote count
                upvotes_response = supabase.table('upvotes').select('id').eq('resource_id', resource['id']).execute()
                upvotes_count = len(upvotes_response.data) if upvotes_response.data else 0

                # Get media files
                media_response = supabase.table('media_files').select("*").eq('resource_id', resource['id']).order('is_primary', desc=True).execute()
                media_files = media_response.data or []

                # Get messages/comments count
                messages_response = supabase.table('messages').select('id').eq('resource_id', resource['id']).eq('message_type', 'comment').execute()
                comments_count = len(messages_response.data) if messages_response.data else 0

                # Get recent messages
                recent_messages_response = supabase.table('messages').select("*, users:user_id(username)").eq('resource_id', resource['id']).order('created_at', desc=True).limit(5).execute()
                recent_messages = recent_messages_response.data or []

                post = {
                    'id': resource['id'],
                    'title': resource['name'],
                    'description': status['status_message'] if status else '',
                    'upvotes': upvotes_count,
                    'comments': comments_count,
                    'crowd': status['crowd_level'] if status else '',
                    'chips': status['chips_available'] if status else '',
                    'queue': status['queue_length'] if status else '',
                    'media_files': media_files,
                    'recent_messages': recent_messages,
                    'created_at': resource.get('created_at', ''),
                    'created_by': resource.get('created_by', '')
                }
                posts.append(post)
            except Exception as e:
                logger.error(f"Error processing resource {resource.get('id', 'unknown')}: {e}")
                continue
                
        posts.sort(key=lambda x: x['upvotes'], reverse=True)
        return posts
    except Exception as e:
        logger.error(f"Error fetching posts: {e}")
        return []


@app.route('/upvote', methods=['POST'])
def upvote():
    try:
        if 'username' not in session:
            return jsonify({'error': 'Login required'}), 401

        resource_id = request.json.get('resource_id')
        user_id = session.get('user_id')
        
        if not resource_id or not user_id:
            return jsonify({'error': 'Missing required data'}), 400

        # Toggle upvote: if exists, delete; else insert
        existing = supabase.table('upvotes').select('id').eq('resource_id', resource_id).eq('user_id', user_id).execute()
        if existing.data:
            supabase.table('upvotes').delete().eq('id', existing.data[0]['id']).execute()
            toggled = 'removed'
        else:
            supabase.table('upvotes').insert({
                'id': str(uuid4()),
                'resource_id': resource_id,
                'user_id': user_id
            }).execute()
            toggled = 'added'
            # Notify the post creator via messages table (best-effort)
            try:
                creator_resp = (
                    supabase.table('status_updates')
                    .select('user_id')
                    .eq('resource_id', resource_id)
                    .order('created_at', desc=False)
                    .limit(1)
                    .execute()
                )
                creator_id = creator_resp.data[0]['user_id'] if creator_resp.data else None
                if creator_id and creator_id != user_id:
                    supabase.table('messages').insert({
                        'id': str(uuid4()),
                        'resource_id': resource_id,
                        'user_id': user_id,
                        'message_text': 'received an upvote',
                        'message_type': 'reaction',
                        'reaction_type': 'upvote'
                    }).execute()
            except Exception as ne:
                logger.warning(f"Notification insert failed: {ne}")

        # Return new upvote count
        upvotes_response = supabase.table('upvotes').select('id').eq('resource_id', resource_id).execute()
        count = len(upvotes_response.data) if upvotes_response.data else 0
        
        return jsonify({'success': True, 'upvotes': count, 'toggled': toggled})
    except Exception as e:
        logger.error(f"Error in upvote function: {e}")
        return jsonify({'error': 'Internal server error'}), 500

# Custom decorator to check if user is logged in
def login_required(f):
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

# Custom decorator to check if user is admin
def admin_required(f):
    def decorated_function(*args, **kwargs):
        if not session.get('is_admin'):
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

@app.route('/')
def index():
    return redirect(url_for('explore'))

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/explore')
def explore():
    try:
        media = (
            supabase.table('media_files')
            .select("*, resources:resource_id(name)")
            .order('created_at', desc=True)
            .limit(100)
            .execute()
        )
        media_items = media.data or []
        # Attach public URLs for rendering
        for item in media_items:
            try:
                file_path = item.get('file_path') or ''
                item['public_url'] = f"{Config.SUPABASE_URL}/storage/v1/object/public/{file_path}" if file_path else ''
            except Exception:
                item['public_url'] = ''

        # Batch load uploader usernames from public.users
        uploader_ids = sorted({i.get('uploaded_by') for i in media_items if i.get('uploaded_by')})
        id_to_username = {}
        if uploader_ids:
            try:
                users_resp = supabase.table('users').select('id, username').in_('id', uploader_ids).execute()
                for u in (users_resp.data or []):
                    id_to_username[u['id']] = u.get('username') or ''
            except Exception as e:
                logger.warning(f"Could not load uploader usernames: {e}")
        for item in media_items:
            item['username'] = id_to_username.get(item.get('uploaded_by'), 'Unknown')
            # upvotes per resource
            try:
                up_resp = supabase.table('upvotes').select('id').eq('resource_id', item.get('resource_id')).execute()
                item['upvotes'] = len(up_resp.data) if up_resp.data else 0
            except Exception:
                item['upvotes'] = 0
    except Exception as e:
        logger.error(f"Error loading explore page: {e}")
        media_items = []
    return render_template('explore.html', media_items=media_items)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        try:
            email = request.form.get('email', '').strip()
            password = request.form.get('password', '').strip()
            
            if not email or not password:
                flash('Please fill in all fields.')
                return render_template('login.html')
            
            # Use Supabase Auth for authentication
            auth_response = supabase.auth.sign_in_with_password({
                "email": email,
                "password": password
            })
            
            if auth_response.user:
                user = auth_response.user
                session['user_id'] = user.id
                session['email'] = user.email
                session['username'] = user.email.split('@')[0]  # Use email prefix as username
                session['is_admin'] = user.email in Config.ADMIN_EMAILS
                session['access_token'] = auth_response.session.access_token
                session['refresh_token'] = auth_response.session.refresh_token
                try:
                    # Attach user session to Supabase client so RLS (e.g., Storage) sees an authenticated user
                    supabase.auth.set_session(session['access_token'], session['refresh_token'])
                except Exception as e:
                    logger.warning(f"Failed to set Supabase auth session: {e}")
                
                flash('Logged in successfully!')
                return redirect(url_for('index'))
            else:
                flash('Invalid credentials.')
                
        except Exception as e:
            logger.error(f"Error in login: {e}")
            flash('Invalid credentials. Please try again.')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        try:
            email = request.form.get('email', '').strip()
            password = request.form.get('password', '').strip()
            username = request.form.get('username', '').strip()
            
            if not email or not password or not username:
                flash('Please fill in all fields.')
                return render_template('register.html')
            
            if len(password) < 6:
                flash('Password must be at least 6 characters long.')
                return render_template('register.html')
            
            # Use Supabase Auth for user registration
            auth_response = supabase.auth.sign_up({
                "email": email,
                "password": password,
                "options": {
                    "data": {
                        "username": username
                    },
                    "email_redirect_to": "http://localhost:5000/confirm"
                }
            })
            
            if auth_response.user:
                # Create user profile in our custom users table
                try:
                    supabase.table('users').insert({
                        'id': auth_response.user.id,
                        'username': username,
                        'email': email,
                        'is_admin': email in Config.ADMIN_EMAILS
                    }).execute()
                except Exception as e:
                    logger.warning(f"Could not create user profile: {e}")
                
                flash('Registration successful! Please check your email to confirm your account.')
                return redirect(url_for('login'))
            else:
                flash('Registration failed. Please try again.')
                
        except Exception as e:
            logger.error(f"Error in register: {e}")
            error_msg = str(e)
            if 'already registered' in error_msg.lower():
                flash('Email already registered. Please use a different email or try logging in.')
            else:
                flash('An error occurred during registration. Please try again.')
    
    return render_template('register.html')

@app.route('/confirm')
def confirm():
    try:
        flash('Email confirmed! You can now log in.', 'success')
    except Exception:
        pass
    return redirect(url_for('login'))

@app.route('/profile')
@login_required
def profile():
    try:
        user_id = session.get('user_id')
        # Posts created = distinct resources the user created a status for (initial create recorded)
        created_resp = (
            supabase.table('status_updates')
            .select('resource_id')
            .eq('user_id', user_id)
            .execute()
        )
        posts_created = len({row['resource_id'] for row in (created_resp.data or [])})

        # Upvotes given by this user
        upvotes_resp = (
            supabase.table('upvotes')
            .select('id')
            .eq('user_id', user_id)
            .execute()
        )
        upvotes_given = len(upvotes_resp.data or [])

        return render_template('profile.html', username=session['username'], posts_created=posts_created, upvotes_given=upvotes_given)
    except Exception as e:
        logger.warning(f"Failed to load profile stats: {e}")
        return render_template('profile.html', username=session['username'], posts_created=0, upvotes_given=0)

@app.route('/my-posts')
@login_required
def my_posts():
    try:
        user_id = session.get('user_id')
        # Find resource ids where user's status update exists (creation recorded)
        status_resp = supabase.table('status_updates').select('resource_id').eq('user_id', user_id).execute()
        resource_ids = list({row['resource_id'] for row in (status_resp.data or [])})

        posts = []
        if resource_ids:
            resources_resp = supabase.table('resources').select('*').in_('id', resource_ids).execute()
            for resource in (resources_resp.data or []):
                # latest status
                status_response = supabase.table('status_updates').select('*').eq('resource_id', resource['id']).order('created_at', desc=True).limit(1).execute()
                status = status_response.data[0] if status_response.data else None
                # media
                media_response = supabase.table('media_files').select('*').eq('resource_id', resource['id']).order('is_primary', desc=True).execute()
                media_files = media_response.data or []
                # build public URLs
                for m in media_files:
                    fp = m.get('file_path') or ''
                    m['public_url'] = f"{Config.SUPABASE_URL}/storage/v1/object/public/{fp}" if fp else ''
                # upvotes count
                try:
                    up_resp = supabase.table('upvotes').select('id').eq('resource_id', resource['id']).execute()
                    upvotes_count = len(up_resp.data) if up_resp.data else 0
                except Exception:
                    upvotes_count = 0
                posts.append({
                    'id': resource['id'],
                    'title': resource['name'],
                    'description': status['status_message'] if status else '',
                    'media_files': media_files,
                    'created_at': resource.get('created_at', ''),
                    'upvotes': upvotes_count
                })
        return render_template('my_posts.html', posts=posts)
    except Exception as e:
        logger.error(f"Error loading my posts: {e}")
        flash('Could not load your posts.')
        return render_template('my_posts.html', posts=[])

@app.route('/delete_post/<post_id>', methods=['POST'])
@login_required
def delete_post(post_id):
    try:
        user_id = session.get('user_id')
        # Verify ownership: user must have created a status_update for this resource
        status_resp = supabase.table('status_updates').select('id').eq('resource_id', post_id).eq('user_id', user_id).execute()
        if not status_resp.data:
            flash('You can only delete your own posts.')
            return redirect(url_for('my_posts'))

        # Delete media objects from storage (best-effort)
        media_resp = supabase.table('media_files').select('file_path').eq('resource_id', post_id).execute()
        for row in (media_resp.data or []):
            fp = row.get('file_path') or ''
            if fp.startswith('media/'):
                object_path = fp[len('media/'):]
                try:
                    supabase.storage.from_('media').remove([object_path])
                except Exception as e:
                    logger.warning(f"Could not delete storage object {object_path}: {e}")

        # Delete DB rows (media_files, status_updates cascade via FK on resources)
        # First delete resource (cascades to status_updates, upvotes, comments, messages, media_files)
        supabase.table('resources').delete().eq('id', post_id).execute()

        flash('Post deleted successfully.')
    except Exception as e:
        logger.error(f"Error deleting post {post_id}: {e}")
        flash('Could not delete the post.')
    return redirect(url_for('my_posts'))

@app.route('/post/<post_id>')
@login_required
def post_detail(post_id):
    try:
        # Load resource
        res = supabase.table('resources').select('*').eq('id', post_id).single().execute()
        resource = res.data or {}
        if not resource:
            flash('Post not found.')
            return redirect(url_for('my_posts'))

        # Latest status
        status_resp = (
            supabase.table('status_updates')
            .select('*')
            .eq('resource_id', post_id)
            .order('created_at', desc=True)
            .limit(1)
            .execute()
        )
        status = status_resp.data[0] if status_resp.data else None

        # Media files
        media_resp = (
            supabase.table('media_files')
            .select('*')
            .eq('resource_id', post_id)
            .order('is_primary', desc=True)
            .execute()
        )
        media_files = media_resp.data or []
        for m in media_files:
            fp = m.get('file_path') or ''
            m['public_url'] = f"{Config.SUPABASE_URL}/storage/v1/object/public/{fp}" if fp else ''

        return render_template('post_detail.html', resource=resource, status=status, media_files=media_files)
    except Exception as e:
        logger.error(f"Error loading post {post_id}: {e}")
        flash('Could not load the post.')
        return redirect(url_for('my_posts'))

@app.route('/admin')
@admin_required
def admin():
    return render_template('admin.html')

@app.route('/logout')
@login_required
def logout():
    try:
        # Sign out from Supabase Auth
        supabase.auth.sign_out()
    except Exception as e:
        logger.warning(f"Error signing out from Supabase: {e}")
    
    # Clear Flask session
    session.clear()
    flash('Logged out successfully.')
    return redirect(url_for('index'))

@app.route('/update_post/<post_id>', methods=['POST'])
@login_required
def update_post(post_id):
    try:
        description = request.form.get('description', '')
        crowd = request.form.get('crowd', '')
        chips = request.form.get('chips', '')
        queue = request.form.get('queue', '')

        # Check if a status update exists for the resource
        status_response = supabase.table('status_updates').select("*").eq('resource_id', post_id).execute()
        status = status_response.data

        if status:
            # Update the existing status update
            supabase.table('status_updates').update({
                'crowd_level': crowd,
                'chips_available': chips,
                'queue_length': queue,
                'status_message': description
            }).eq('resource_id', post_id).execute()
        else:
            # Create a new status update
            supabase.table('status_updates').insert({
                'id': str(uuid4()),
                'resource_id': post_id,
                'crowd_level': crowd,
                'chips_available': chips,
                'queue_length': queue,
                'status_message': description
            }).execute()

        flash('Post updated successfully!')
        return redirect(url_for('index'))
    except Exception as e:
        logger.error(f"Error updating post {post_id}: {e}")
        flash('An error occurred while updating the post.')
        return redirect(url_for('index'))

@app.route('/create_post', methods=['GET', 'POST'])
@login_required
def create_post():
    if request.method == 'POST':
        try:
            title = request.form.get('title', '').strip()
            description = request.form.get('description', '').strip()
            files = request.files.getlist('media_files')

            if not title:
                flash('Title is required.')
                return render_template('create_post.html')
            
            if not description:
                flash('Description is required.')
                return render_template('create_post.html')

            # Insert new resource
            resource_data = {
                'id': str(uuid4()),
                'name': title,
            }
            supabase.table('resources').insert(resource_data).execute()

            # Insert initial status update
            status_data = {
                'id': str(uuid4()),
                'resource_id': resource_data['id'],
                'status_message': description,
                'user_id': session.get('user_id')
            }
            supabase.table('status_updates').insert(status_data).execute()

            # Ensure authenticated session for Storage RLS
            try:
                if session.get('access_token') and session.get('refresh_token'):
                    supabase.auth.set_session(session['access_token'], session['refresh_token'])
            except Exception as e:
                logger.warning(f"Could not set session before upload: {e}")

            # Handle media uploads
            if files:
                for idx, file in enumerate(files):
                    if not file or file.filename == '':
                        continue
                    if not allowed_file(file.filename):
                        continue
                    upload_info = upload_to_supabase_storage(file, resource_data['id'], session.get('user_id'))
                    if not upload_info:
                        continue
                    file_type = get_file_type(upload_info['file_name'])
                    try:
                        supabase.table('media_files').insert({
                            'id': str(uuid4()),
                            'resource_id': resource_data['id'],
                            'file_name': upload_info['file_name'],
                            'file_path': upload_info['file_path'],
                            'file_type': file_type,
                            'file_size': upload_info['file_size'],
                            'mime_type': upload_info['mime_type'],
                            'uploaded_by': session.get('user_id'),
                            'is_primary': idx == 0
                        }).execute()
                    except Exception as e:
                        logger.warning(f"Failed to record media file: {e}")

            flash('Post created successfully!')
            return redirect(url_for('index'))
        except Exception as e:
            logger.error(f"Error creating post: {e}")
            flash('An error occurred while creating the post.')
    return render_template('create_post.html')

if __name__ == '__main__':
    app.run(debug=True)
