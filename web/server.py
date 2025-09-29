# server.py
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, Response
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import joinedload
from sqlalchemy import text
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta, timezone
import os ,csv ,re, json
from pathlib import Path
from io import StringIO

app = Flask(__name__, template_folder='pages', static_folder='static') # static 參數可以不加，視乎你的靜態資料夾是什麽名字，預設是static
app.config['SECRET_KEY'] = 'key'
basedir = os.path.abspath(os.path.dirname(__file__))
db_path = os.path.join(basedir, 'db', 'netcafe.db')
os.makedirs(os.path.dirname(db_path), exist_ok=True)
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# 添加 nl2br 過濾器
@app.template_filter('nl2br')
def nl2br_filter(text):
    if text is None:
        return ""
    # 將換行符替換為 <br> 標籤
    return re.sub(r'\r\n|\n|\r', '<br>', str(text))

# 在 server.py 或相關文件中添加
@app.template_filter('utc8')
def utc8_filter(dt):
    if dt is None:
        return ""
    
    # 如果已經是意識型時間對象，直接轉換
    if dt.tzinfo is not None:
        return dt.astimezone(timezone(timedelta(hours=8)))
    
    # 如果是原生時間對象，假定為 UTC 並轉換
    utc_time = dt.replace(tzinfo=timezone.utc)
    return utc_time.astimezone(timezone(timedelta(hours=8)))

@app.template_filter('utc8_strftime')
def utc8_strftime_filter(dt, format_str='%Y-%m-%d %H:%M'):
    if dt is None:
        return ""
    
    utc8_time = utc8_filter(dt)
    return utc8_time.strftime(format_str)

db = SQLAlchemy(app)

@app.template_filter('load_store_data')
def load_store_data_filter(filename=os.path.join(os.path.abspath(os.path.dirname(__file__)), 'static', 'data/store.json')):
    """加載本平臺數據的 template filter"""
    try:
        with open(os.path.join(os.path.abspath(os.path.dirname(__file__)), 'static', 'data/store.json'), 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data
    except Exception as e:
        print(f"加載商店數據失敗: {e}")
        return {}

# 資料庫模型
class User(db.Model):
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20))
    balance = db.Column(db.Float, default=0)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Computer(db.Model):
    __tablename__ = 'computer'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    type = db.Column(db.String(50), nullable=False)  # normal, gaming, vip
    status = db.Column(db.String(20), default='available')  # available, in_use, maintenance
    specs = db.Column(db.Text)
    hourly_rate = db.Column(db.Float, nullable=False)

class Reservation(db.Model):
    __tablename__ = 'reservation'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    computer_id = db.Column(db.Integer, db.ForeignKey('computer.id'), nullable=False)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    total_cost = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='active')  # active, completed, cancelled
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    # 添加關係
    user = db.relationship('User', backref='reservations')
    computer = db.relationship('Computer', backref='reservations')
    
    @property
    def duration(self):
        """計算使用時數"""
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds() / 3600
        return 0

class ContactMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20))
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_read = db.Column(db.Boolean, default=False)

# 頁面建立的資料表
class HomeService(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    icon = db.Column(db.String(50))  # Font Awesome 圖標類名
    display_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class PricingPlan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    plan_name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.String(50), nullable=False)
    discount = db.Column(db.String(100))
    category = db.Column(db.String(50))
    display_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class PageContent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content_key = db.Column(db.String(100), nullable=False, unique=True)
    content_value = db.Column(db.Text, nullable=False)
    content_type = db.Column(db.String(50), default='text')  # text, html, json
    description = db.Column(db.String(200))  # 說明這個內容的用途
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# 創建資料庫表
with app.app_context():
    db.create_all()
    #user = User.query.filter_by(username='wangtry').first()
    #user.balance = 100
    #db.session.commit()
    '''
    admin = Computer(
        name='wt1001',
        type='gaming',
        status='available',
        specs='28GB',
        hourly_rate = 45
    )
    db.session.add(admin)
    db.session.commit()
    '''

# 路由
@app.route('/')
def home():
    services = HomeService.query.filter_by(is_active=True).order_by(HomeService.display_order).all()
    pricing_plans = PricingPlan.query.filter_by(is_active=True).order_by(PricingPlan.display_order).all()
    page_contents = {}
    contents = PageContent.query.filter_by(is_active=True).all()
    for content in contents:
        page_contents[content.content_key] = content.content_value
    
    return render_template('index.html', 
                         services=services, 
                         pricing_plans=pricing_plans,
                         page_contents=page_contents)

@app.route("/member")
def member():
    return redirect('/member/login')

@app.route('/member/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['is_admin'] = user.is_admin
            flash('登入成功！', 'success')
            if user.is_admin: return redirect('/admin')
            return redirect(url_for('member_dashboard'))
        else:
            flash('帳號或密碼錯誤', 'danger')
    with open(os.path.join(os.path.abspath(os.path.dirname(__file__)), 'static', 'data/store.json'), 'r', encoding='utf-8') as f: data = json.load(f)
    return render_template('login.html', storeName=data["storeName"])

@app.route('/member/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = generate_password_hash(request.form['password'])
        email = request.form['email']
        phone = request.form['phone']
        
        # 檢查用戶名是否已存在
        if User.query.filter_by(username=username).first():
            flash('用戶名已存在', 'danger')
            return redirect(url_for('register'))
        
        # 檢查郵箱是否已存在
        if User.query.filter_by(email=email).first():
            flash('郵箱已註冊', 'danger')
            return redirect(url_for('register'))
        
        # 創建新用戶
        new_user = User(
            username=username,
            password=password,
            email=email,
            phone=phone
        )
        
        db.session.add(new_user)
        db.session.commit()
        
        flash('註冊成功，請登入', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/member/dashboard')
def member_dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    reservations = Reservation.query.filter_by(user_id=user.id).order_by(Reservation.start_time.desc()).limit(5).all()
    
    return render_template('member/dashboard.html', user=user, reservations=reservations, Computer=Computer)

@app.route('/member/logout')
def logout():
    session.clear()
    flash('您已成功登出', 'success')
    return redirect(url_for('home'))

@app.route('/computers')
def computer_list():
    computers = Computer.query.all()
    return render_template('member/computers.html', computers=computers)

@app.route('/reserve', methods=['GET', 'POST'])
def reserve_computer():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        data = request.json
        computer_id = data['computer_id']
        hours = int(data['hours'])
        
        computer = Computer.query.get(computer_id)
        user = User.query.get(session['user_id'])
        
        if computer.status != 'available':
            flash('該電腦目前不可用', 'danger')
            return redirect(url_for('computer_list'))
        
        total_cost = computer.hourly_rate * hours
        
        if user.balance < total_cost:
            flash('餘額不足，請先充值', 'danger')
            return redirect(url_for('member_dashboard'))
        
        # 扣除費用
        user.balance -= total_cost
        
        # 創建預約
        start_time = datetime.utcnow()
        end_time = datetime.utcnow() + timedelta(hours=hours)
        
        reservation = Reservation(
            user_id=user.id,
            computer_id=computer.id,
            start_time=start_time,
            end_time=end_time,
            total_cost=total_cost
        )
        
        # 更新電腦狀態
        computer.status = 'in_use'
        
        db.session.add(reservation)
        db.session.commit()
        
        flash(f'預約成功！已扣除 {total_cost} 元', 'success')
        return redirect(url_for('member_dashboard'))
    
    return redirect(url_for('computer_list'))

@app.route('/contact', methods=['POST'])
def contact():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        phone = request.form.get('phone', '')
        message = request.form['message']
        
        new_message = ContactMessage(
            name=name,
            email=email,
            phone=phone,
            message=message
        )
        
        db.session.add(new_message)
        db.session.commit()
        
        flash('感謝您的訊息，我們會盡快回覆您！', 'success')
        return redirect(url_for('home'))

# 管理員路由
@app.route('/admin')
def admin_dashboard():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    # 獲取統計數據
    total_users = User.query.count()
    total_computers = Computer.query.count()
    active_reservations = Reservation.query.filter_by(status='active').count()
    unread_messages = ContactMessage.query.filter_by(is_read=False).count()
    
    return render_template('admin/dashboard.html', 
                         total_users=total_users,
                         total_computers=total_computers,
                         active_reservations=active_reservations,
                         unread_messages=unread_messages)

@app.route('/admin/register', methods=['GET', 'POST'])
def admin_register():
    # 檢查是否已有管理員，防止隨意註冊
    if User.query.filter_by(is_admin=True).count() >= 5:
            return redirect(url_for('login'))
    
    if request.method == 'POST':
        # 獲取表單數據
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        invite_code = request.form.get('invite_code', '').strip()
        
        # 基本驗證
        errors = []
        
        # 驗證邀請碼 (實際應用中應該從數據庫驗證)
        if invite_code != 'WC666':  # 替換為您的邀請碼
            errors.append('無效的管理員邀請碼')
        
        # 驗證用戶名
        if not username or len(username) < 4 or len(username) > 20:
            errors.append('用戶名必須是4-20個字符')
        elif not username.isalnum():
            errors.append('用戶名只能包含字母和數字')
        elif User.query.filter_by(username=username).first():
            errors.append('該用戶名已被使用')
        
        # 驗證郵箱
        if not email or '@' not in email:
            errors.append('請輸入有效的電子郵件')
        elif User.query.filter_by(email=email).first():
            errors.append('該郵箱已被註冊')
        
        # 驗證密碼
        if not password or len(password) < 8:
            errors.append('密碼至少需要8個字符')
        elif not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
            errors.append('密碼必須包含字母和數字')
        elif password != confirm_password:
            errors.append('兩次輸入的密碼不一致')
        
        # 如果有錯誤，返回錯誤訊息
        if errors:
            for error in errors:
                flash(error, 'danger')
            return redirect(url_for('admin_register'))
        
        # 創建管理員帳戶
        try:
            admin = User(
                username=username,
                email=email,
                password=generate_password_hash(password),
                is_admin=True,
                created_at=datetime.utcnow()
            )
            
            db.session.add(admin)
            db.session.commit()
            
            flash('管理員帳戶創建成功！', 'success')
            
            # 如果是已登入管理員創建新管理員，返回管理員列表
            if 'user_id' in session and session.get('is_admin'):
                return redirect(url_for('admin_users'))
            
            # 否則導向登入頁面
            return redirect(url_for('login'))
            
        except Exception as e:
            db.session.rollback()
            flash('創建管理員帳戶時發生錯誤: {}'.format(str(e)), 'danger')
            return redirect(url_for('admin_register'))
    
    # GET 請求顯示註冊頁面
    return render_template('admin/admin_register.html')

@app.route('/admin/users')
def admin_users():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    query = User.query
    
    if search:
        query = query.filter(
            User.username.ilike(f'%{search}%') |
            User.email.ilike(f'%{search}%') |
            User.phone.ilike(f'%{search}%')
        )
    users = query.order_by(User.created_at.desc()).paginate(page=page, per_page=10)
    return render_template('admin/users.html', users=users.items, pagination=users)


1# 獲取會員資料 (AJAX)
@app.route('/admin/user/<int:user_id>/data')
def admin_user_data(user_id):
    user = User.query.get_or_404(user_id)
    return jsonify({
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'phone': user.phone,
        'balance': user.balance,
        'is_admin': user.is_admin
    })

# 新增會員
@app.route('/admin/user/add', methods=['POST'])
def admin_add_user():
    data = request.form
    
    # 驗證
    if User.query.filter_by(username=data['username']).first():
        return jsonify({'error': '用戶名已存在'}), 400
        
    if User.query.filter_by(email=data['email']).first():
        return jsonify({'error': '電子郵件已註冊'}), 400
    
    # 創建會員
    user = User(
        username=data['username'],
        email=data['email'],
        phone=data.get('phone'),
        balance=float(data.get('balance', 0)),
        is_admin=data.get('is_admin') == 'true'
    )
    
    # 如果有設置密碼
    if data.get('password'):
        user.password = generate_password_hash(data['password'])
    
    db.session.add(user)
    db.session.commit()
    
    return jsonify({'success': True})

# 編輯會員
@app.route('/admin/user/<int:user_id>/edit', methods=['PUT'])
def admin_edit_user(user_id):
    user = User.query.get_or_404(user_id)
    data = request.form
    
    # 更新資料
    user.username = data['username']
    user.email = data['email']
    user.phone = data.get('phone')
    user.balance = float(data.get('balance', 0))
    user.is_admin = data.get('is_admin') == 'true'
    
    # 如果有設置新密碼
    if data.get('password'):
        user.password = generate_password_hash(data['password'])
    
    db.session.commit()
    return jsonify({'success': True})

# 刪除會員
@app.route('/admin/user/<int:user_id>/delete', methods=['POST'])
def admin_delete_user(user_id):
    user = User.query.get_or_404(user_id)
    
    # 防止刪除自己
    if user.id == session['user_id']:
        return jsonify({'error': '不能刪除自己的帳戶'}), 400
    
    db.session.delete(user)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/admin/computers')
def admin_computers():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    computers = Computer.query.all()
    return render_template('admin/computers.html', computers=computers)

@app.route('/admin/computer/<int:computer_id>/edit', methods=['POST'])
def admin_edit_computer(computer_id):
    computer = Computer.query.get_or_404(computer_id)
    computer.name = request.form.get('name', computer.name)
    computer.type = request.form.get('type', computer.type)
    computer.status = request.form.get('status', computer.status)
    computer.hourly_rate = float(request.form.get('hourly_rate', computer.hourly_rate))
    db.session.commit()
    return jsonify({'status': 'success'})

@app.route('/admin/computer/<int:computer_id>/delete', methods=['POST'])
def admin_delete_computer(computer_id):
    computer = Computer.query.get_or_404(computer_id)
    db.session.delete(computer)
    db.session.commit()
    return jsonify({'status': 'success'})

@app.route('/admin/computer/add', methods=['POST'])
def admin_add_computer():
    new_computer = Computer(
        name=request.form['name'],
        type=request.form['type'],
        status=request.form['status'],
        hourly_rate=float(request.form['hourly_rate']),
        specs=request.form.get('specs', '')
    )
    db.session.add(new_computer)
    db.session.commit()
    return jsonify({'status': 'success'})

@app.route('/admin/reservations')
def admin_reservations():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    username = request.args.get('username', '')
    
    # 正確使用 joinedload - 對關係屬性而不是列屬性
    query = Reservation.query.options(
        joinedload(Reservation.user),  # 這是關係屬性
        joinedload(Reservation.computer)  # 這是關係屬性
    )
    
    # 應用篩選條件
    if status:
        query = query.filter(Reservation.status == status)
    
    if start_date:
        try:
            start_date = datetime.strptime(start_date, '%Y-%m-%d')
            query = query.filter(Reservation.start_time >= start_date)
        except ValueError:
            pass
    
    if end_date:
        try:
            end_date = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(Reservation.start_time < end_date)
        except ValueError:
            pass
    
    if username:
        # 對於用戶名篩選，需要明確聯接 User 表
        query = query.join(User).filter(User.username.ilike(f'%{username}%'))
    
    # 獲取統計數據
    active_count = Reservation.query.filter_by(status='active').count()
    completed_count = Reservation.query.filter_by(status='completed').count()
    cancelled_count = Reservation.query.filter_by(status='cancelled').count()
    
    # 分頁查詢
    reservations = query.order_by(Reservation.start_time.desc()).paginate(
        page=page, per_page=20
    )
    
    return render_template('admin/reservations.html',
                         reservations=reservations.items,
                         pagination=reservations,
                         active_count=active_count,
                         completed_count=completed_count,
                         cancelled_count=cancelled_count)

@app.route('/admin/reservation/<int:reservation_id>/complete', methods=['POST'])
def complete_reservation(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)
    
    if reservation is None: return jsonify({'error': '找不到預訂ID'}), 400

    r = Reservation.query.filter_by(id=reservation_id).first()
    if r.computer_id == 'wc1005': # 這裏電腦編號ID 按照實況 需要時變換
        reservation.status = 'completed'
        db.session.commit()
        return jsonify({'success': True})

    if reservation.status != 'active':
        return jsonify({'error': '只能完成使用中的預訂'}), 400
    
    reservation.status = 'completed'
    reservation.computer.status = 'available'
    reservation.computer.current_user_id = None
    
    db.session.commit()
    return jsonify({'success': True})

@app.route('/admin/reservation/<int:reservation_id>/cancel', methods=['POST'])
def cancel_reservation(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)
    
    if reservation is None: return jsonify({'error': '找不到預訂ID'}), 400

    r = Reservation.query.filter_by(id=reservation_id).first()
    if r.computer_id == 'wc1005': # 這裏電腦編號ID 按照實況 需要時變換
        return jsonify({'error': '不能退款'})

    if reservation.status != 'active':
        return jsonify({'error': '只能取消使用中的預訂'}), 400
    
    # 退款處理 (根據需求實現)
    user = reservation.user
    user.balance += reservation.total_cost
    
    reservation.status = 'cancelled'
    reservation.computer.status = 'available'
    reservation.computer.current_user_id = None
    db.session.commit()
    
    return jsonify({'success': True})

@app.route('/admin/reservation/<int:reservation_id>/detail')
def reservation_detail(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)
    return render_template('admin/reservation_detail.html', reservation=reservation)

@app.route('/admin/reservations/export')
def export_reservations():
    # 實現匯出功能 (CSV或Excel)
    # 獲取篩選參數
    status = request.args.get('status', '')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    username = request.args.get('username', '')
    
    # 構建查詢 (與列表頁面相同)
    query = Reservation.query.join(User).join(Computer)
    
    if status:
        query = query.filter(Reservation.status == status)
    
    if start_date:
        start_date = datetime.strptime(start_date, '%Y-%m-%d')
        query = query.filter(Reservation.start_time >= start_date)
    
    if end_date:
        end_date = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
        query = query.filter(Reservation.start_time < end_date)
    
    if username:
        query = query.filter(User.username.ilike(f'%{username}%'))
    
    reservations = query.order_by(Reservation.start_time.desc()).all()
    
    # 創建CSV內容
    output = StringIO()
    writer = csv.writer(output)
    
    # 寫入表頭 (繁體中文)
    writer.writerow([
        '預訂ID', '用戶名', '電子郵件', '電話', 
        '電腦名稱', '電腦類型', '開始時間', '結束時間', 
        '使用時數', '總費用', '狀態', '創建時間'
    ])
    
    # 寫入數據
    for res in reservations:
        writer.writerow([
            res.id,
            res.user.username,
            res.user.email,
            res.user.phone or '',
            res.computer.name,
            res.computer.type,
            res.start_time.strftime('%Y-%m-%d %H:%M:%S'),
            res.end_time.strftime('%Y-%m-%d %H:%M:%S'),
            f"{res.duration:.1f}",
            f"{res.total_cost:.2f}",
            res.status,
            res.created_at.strftime('%Y-%m-%d %H:%M:%S')
        ])
    
    # 創建響應
    response = Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={
            'Content-Disposition': 'attachment; filename=reservations_export.csv',
            'Content-type': 'text/csv; charset=utf-8'
        }
    )
    
    return response

@app.route('/admin/messages')
def admin_messages():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    messages = ContactMessage.query.order_by(ContactMessage.created_at.desc()).all()
    read_count = ContactMessage.query.filter_by(is_read=True).count()
    unread_count = ContactMessage.query.filter_by(is_read=False).count()
    
    return render_template('admin/messages.html', 
                         messages=messages,
                         read_count=read_count,
                         unread_count=unread_count)

@app.route('/admin/message/<int:message_id>/detail')
def message_detail(message_id):
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    message = ContactMessage.query.get_or_404(message_id)
    return render_template('admin/message_detail.html', message=message)

@app.route('/admin/message/<int:message_id>/mark-read', methods=['POST'])
def mark_message_read(message_id):
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    message = ContactMessage.query.get_or_404(message_id)
    message.is_read = True
    db.session.commit()
    return jsonify({'success': True})

@app.route('/admin/message/<int:message_id>/delete', methods=['POST'])
def delete_message(message_id):
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    message = ContactMessage.query.get_or_404(message_id)
    db.session.delete(message)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/admin/message/create', methods=['POST'])
def create_message():
    message = ContactMessage(name=request.form.get('name'), phone=request.form.get('phone'), email=request.form.get('email'), message=request.form.get('message'))
    db.session.add(message)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/admin/services')
def admin_services():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    services = HomeService.query.order_by(HomeService.display_order).all()
    return render_template('admin/services.html', services=services)

@app.route('/admin/services/create', methods=['GET', 'POST'])
def create_service():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        try:
            service = HomeService(
                title=request.form['title'],
                description=request.form['description'],
                icon=request.form.get('icon', 'fas fa-cog'),
                display_order=int(request.form.get('display_order', 0)),
                is_active=request.form.get('is_active') == 'true'
            )
            db.session.add(service)
            db.session.commit()
            flash('服務項目新增成功!', 'success')
            return redirect(url_for('admin_services'))
        except Exception as e:
            db.session.rollback()
            flash(f'新增失敗: {str(e)}', 'danger')
    
    return render_template('admin/service_form.html')

@app.route('/admin/services/<int:id>/edit', methods=['GET', 'POST'])
def edit_service(id):
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    service = HomeService.query.get_or_404(id)
    
    if request.method == 'POST':
        try:
            service.title = request.form['title']
            service.description = request.form['description']
            service.icon = request.form.get('icon', 'fas fa-cog')
            service.display_order = int(request.form.get('display_order', 0))
            service.is_active = request.form.get('is_active') == 'true'
            service.updated_at = datetime.utcnow()
            
            db.session.commit()
            flash('服務項目更新成功!', 'success')
            return redirect(url_for('admin_services'))
        except Exception as e:
            db.session.rollback()
            flash(f'更新失敗: {str(e)}', 'danger')
    
    return render_template('admin/service_form.html', service=service)

@app.route('/admin/services/<int:id>/delete', methods=['POST'])
def delete_service(id):
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    service = HomeService.query.get_or_404(id)
    try:
        db.session.delete(service)
        db.session.commit()
        flash('服務項目刪除成功!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'刪除失敗: {str(e)}', 'danger')
    
    return redirect(url_for('admin_services'))

# 收費方案管理
@app.route('/admin/pricing')
def admin_pricing():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    plans = PricingPlan.query.order_by(PricingPlan.display_order).all()
    return render_template('admin/pricing.html', plans=plans)

@app.route('/admin/pricing/create', methods=['GET', 'POST'])
def create_pricing():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        try:
            # 處理分類選擇
            category = request.form.get('category', '標準方案')
            custom_category = request.form.get('custom_category', '').strip()
            
            # 如果選擇"其他"且有自定義分類，使用自定義分類
            if category == '其他' and custom_category:
                category = custom_category
            
            plan = PricingPlan(
                plan_name=request.form['plan_name'],
                price=request.form['price'],
                discount=request.form.get('discount', ''),
                category=category,
                display_order=int(request.form.get('display_order', 0)),
                is_active=request.form.get('is_active') == 'true'
            )
            db.session.add(plan)
            db.session.commit()
            flash('價格方案新增成功!', 'success')
            return redirect(url_for('admin_pricing'))
        except Exception as e:
            db.session.rollback()
            flash(f'新增失敗: {str(e)}', 'danger')
    
    return render_template('admin/pricing_form.html')

@app.route('/admin/pricing/<int:id>/edit', methods=['GET', 'POST'])
def edit_pricing(id):
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    plan = PricingPlan.query.get_or_404(id)
    
    if request.method == 'POST':
        try:
            # 處理分類選擇
            category = request.form.get('category', '標準方案')
            custom_category = request.form.get('custom_category', '').strip()
            
            # 如果選擇"其他"且有自定義分類，使用自定義分類
            if category == '其他' and custom_category:
                category = custom_category
            
            plan.plan_name = request.form['plan_name']
            plan.price = request.form['price']
            plan.discount = request.form.get('discount', '')
            plan.category = category
            plan.display_order = int(request.form.get('display_order', 0))
            plan.is_active = request.form.get('is_active') == 'true'
            plan.updated_at = datetime.utcnow()
            
            db.session.commit()
            flash('價格方案更新成功!', 'success')
            return redirect(url_for('admin_pricing'))
        except Exception as e:
            db.session.rollback()
            flash(f'更新失敗: {str(e)}', 'danger')
    
    return render_template('admin/pricing_form.html', plan=plan)

@app.route('/admin/pricing/<int:id>/delete', methods=['POST'])
def delete_pricing(id):
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    plan = PricingPlan.query.get_or_404(id)
    try:
        db.session.delete(plan)
        db.session.commit()
        flash('收費方案刪除成功!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'刪除失敗: {str(e)}', 'danger')
    
    return redirect(url_for('admin_pricing'))

# 可以管理及修改主頁description文字
@app.route('/admin/contents')
def admin_contents():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    contents = PageContent.query.order_by(PageContent.content_key).all()
    return render_template('admin/contents.html', contents=contents)

@app.route('/admin/contents/create', methods=['GET', 'POST'])
def create_content():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        try:
            content = PageContent(
                content_key=request.form['content_key'],
                content_value=request.form['content_value'],
                content_type=request.form.get('content_type', 'text'),
                description=request.form.get('description', ''),
                is_active=request.form.get('is_active') == 'true'
            )
            db.session.add(content)
            db.session.commit()
            flash('頁面內容新增成功!', 'success')
            return redirect(url_for('admin_contents'))
        except Exception as e:
            db.session.rollback()
            flash(f'新增失敗: {str(e)}', 'danger')
    
    return render_template('admin/content_form.html')

@app.route('/admin/contents/<int:id>/edit', methods=['GET', 'POST'])
def edit_content(id):
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    content = PageContent.query.get_or_404(id)
    
    if request.method == 'POST':
        try:
            content.content_key = request.form['content_key']
            content.content_value = request.form['content_value']
            content.content_type = request.form.get('content_type', 'text')
            content.description = request.form.get('description', '')
            content.is_active = request.form.get('is_active') == 'true'
            content.updated_at = datetime.utcnow()
            
            db.session.commit()
            flash('頁面內容更新成功!', 'success')
            return redirect(url_for('admin_contents'))
        except Exception as e:
            db.session.rollback()
            flash(f'更新失敗: {str(e)}', 'danger')
    
    return render_template('admin/content_form.html', content=content)

@app.route('/admin/contents/<int:id>/delete', methods=['POST'])
def delete_content(id):
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    content = PageContent.query.get_or_404(id)
    try:
        db.session.delete(content)
        db.session.commit()
        flash('頁面內容刪除成功!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'刪除失敗: {str(e)}', 'danger')
    
    return redirect(url_for('admin_contents'))

# 用戶區域
@app.route('/member/history')
def member_history():
    page = request.args.get('page', 1, type=int)
    transaction_type = request.args.get('type', '')
    
    query = Reservation.query.filter_by(user_id=session['user_id'])
    
    if transaction_type:
        query = query.filter_by(status=transaction_type)
    
    transactions = query.order_by(Reservation.created_at.desc()).paginate(
        page=page, per_page=15
    )
    
    return render_template('member/history.html', 
                         transactions=transactions.items,
                         pagination=transactions)

@app.route('/member/edit_profile', methods=['GET', 'POST'])
def member_edit_profile():
    user = User.query.get(session['user_id'])
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        current_password = request.form.get('current_password', '')
        new_password = request.form.get('new_password', '')
        
        errors = []
        
        # 驗證郵箱
        if not email:
            errors.append('電子郵件不能為空')
        elif email != user.email and User.query.filter_by(email=email).first():
            errors.append('該郵箱已被使用')
        
        # 驗證密碼修改
        if new_password:
            if not current_password:
                errors.append('修改密碼需要提供當前密碼')
            elif not check_password_hash(user.password, current_password):
                errors.append('當前密碼不正確')
            elif len(new_password) < 8:
                errors.append('新密碼至少需要8個字符')
            elif not any(c.isalpha() for c in new_password) or not any(c.isdigit() for c in new_password):
                errors.append('新密碼必須包含字母和數字')
        
        if errors:
            for error in errors:
                flash(error, 'danger')
            return redirect(url_for('member_edit_profile'))
        
        # 更新資料
        user.email = email
        user.phone = phone if phone else None
        
        if new_password:
            user.password = generate_password_hash(new_password)
            flash('密碼修改成功', 'success')
        
        db.session.commit()
        flash('個人資料更新成功', 'success')
        return redirect(url_for('member_dashboard'))
    
    return render_template('member/edit_profile.html', user=user)

@app.route('/member/recharge')
def member_recharge():
    return render_template('member/recharge.html')

# Wbank 收款
@app.route("/wbank/catchup/<amount>")
def wbank_rece(amount):
    if 'user_id' not in session:
        return jsonify({"status": "error", "message": "請先登入系統"}), 401
    msg = request.args.get('status')
    if msg != 'success': return jsonify(msg="WBank 付款失敗")
    user = User.query.get_or_404(session['user_id'])
    user.balance += float(amount)
    start_time = datetime.utcnow()
        
    reservation = Reservation(
        user_id=user.id,
        computer_id='wc1005',
        start_time=start_time,
        end_time=start_time,
        total_cost=amount
    )
    db.session.add(reservation)
    db.session.commit()
    return redirect('/member/dashboard')
# 添加 current_user 到模板全局變量
@app.context_processor
def inject_user():
    if 'user_id' in session:
        user = User.query.get(session['user_id'])
        return dict(current_user=user)
    return dict(current_user=None)

# 在應用啟動時檢查預設管理員帳戶
def check_admin_account():
    with app.app_context():
        with open(os.path.join(os.path.abspath(os.path.dirname(__file__)), 'static', 'data/store.json'), 'r', encoding='utf-8') as f: data = json.load(f)
        if not User.query.filter_by(username=data['admin']).first():
            # 創建預設管理員帳戶
            admin = User(
                username=data['admin'],
                email='no-reply@wnet.com',
                password=generate_password_hash(data['adminPw']),
                is_admin=True
            )
            db.session.add(admin)
            db.session.commit()
            print('已創建預設管理員帳戶: {}/{}'.format(data['admin'], data['adminPw']))

def clear_all():
    # 請注意，調用這個功能前，確保真的要刪除所有記錄.
    with app.app_context():
        db.session.query(User).delete()
        db.session.query(Computer).delete()
        db.session.query(Reservation).delete()
        db.session.query(HomeService).delete()
        db.session.query(PricingPlan).delete()
        db.session.query(PageContent).delete()
        db.session.commit()

# 在應用啟動時調用
if __name__ == '__main__':
    check_admin_account()
    app.run(host='0.0.0.0', debug=True)