import subprocess, json

subprocess.run(['pip', 'install', '-r', 'install.txt'])

def 寫入(things):
    with open('./static/data/store.json', 'w', encoding='utf-8') as f:
        json.dump(things, f)

from flask import Flask, jsonify, request, redirect

app = Flask(__name__)

@app.route("/")
def no_things():
    return redirect('/init')

@app.route('/init')
def index():
    return """
    <!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>商店設定</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        }
        
        body {
            background: linear-gradient(135deg, #6a11cb 0%, #2575fc 100%);
            min-height: 100vh;
            display: flex;
            justify-content: center;
            align-items: center;
            padding: 20px;
        }
        
        .container {
            width: 100%;
            max-width: 500px;
            background: white;
            border-radius: 20px;
            box-shadow: 0 15px 30px rgba(0, 0, 0, 0.2);
            overflow: hidden;
        }
        
        .header {
            background: linear-gradient(135deg, #4a00e0 0%, #8e2de2 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }
        
        .header h1 {
            font-size: 28px;
            margin-bottom: 10px;
        }
        
        .header p {
            opacity: 0.9;
            font-size: 16px;
        }
        
        .form-container {
            padding: 30px;
        }
        
        .form-group {
            margin-bottom: 25px;
            position: relative;
        }
        
        label {
            display: block;
            margin-bottom: 8px;
            font-weight: 600;
            color: #333;
            font-size: 15px;
        }
        
        input {
            width: 100%;
            padding: 14px;
            border: 2px solid #e1e1e1;
            border-radius: 10px;
            font-size: 16px;
            transition: all 0.3s;
        }
        
        input:focus {
            border-color: #6a11cb;
            outline: none;
            box-shadow: 0 0 0 3px rgba(106, 17, 203, 0.1);
        }
        
        .password-container {
            position: relative;
        }
        
        .toggle-password {
            position: absolute;
            right: 15px;
            top: 50%;
            transform: translateY(-50%);
            background: none;
            border: none;
            color: #6a11cb;
            cursor: pointer;
            font-size: 14px;
        }
        
        .submit-btn {
            background: linear-gradient(135deg, #6a11cb 0%, #2575fc 100%);
            color: white;
            border: none;
            padding: 16px;
            width: 100%;
            border-radius: 10px;
            font-size: 18px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s;
            margin-top: 10px;
        }
        
        .submit-btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 7px 15px rgba(106, 17, 203, 0.3);
        }
        
        .submit-btn:disabled {
            background: #cccccc;
            cursor: not-allowed;
            transform: none;
            box-shadow: none;
        }
        
        .loading {
            display: none;
            text-align: center;
            margin-top: 20px;
        }
        
        .spinner {
            border: 4px solid rgba(106, 17, 203, 0.2);
            border-radius: 50%;
            border-top: 4px solid #6a11cb;
            width: 40px;
            height: 40px;
            animation: spin 1s linear infinite;
            margin: 0 auto 15px;
        }
        
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
        
        .logo-preview {
            text-align: center;
            margin-bottom: 20px;
        }
        
        .logo-preview img {
            max-width: 120px;
            max-height: 120px;
            border-radius: 10px;
            border: 2px dashed #e1e1e1;
            padding: 10px;
        }
        
        .logo-upload {
            display: flex;
            flex-direction: column;
            align-items: center;
        }
        
        .logo-upload-btn {
            background: #f5f5f5;
            border: 2px dashed #6a11cb;
            color: #6a11cb;
            padding: 10px 20px;
            border-radius: 8px;
            cursor: pointer;
            margin-top: 10px;
            transition: all 0.3s;
        }
        
        .logo-upload-btn:hover {
            background: #6a11cb;
            color: white;
        }
        
        .success-message {
            display: none;
            text-align: center;
            background: #d4edda;
            color: #155724;
            padding: 15px;
            border-radius: 10px;
            margin-top: 20px;
        }
        
        .error-message {
            display: none;
            text-align: center;
            background: #f8d7da;
            color: #721c24;
            padding: 15px;
            border-radius: 10px;
            margin-top: 20px;
        }
        
        @media (max-width: 600px) {
            .container {
                border-radius: 15px;
            }
            
            .header {
                padding: 20px;
            }
            
            .form-container {
                padding: 20px;
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>商店設定</h1>
            <p>請填寫您的商店基本資訊</p>
        </div>
        
        <div class="form-container">
            <form id="store-setup-form">
                <div class="logo-preview">
                    <img id="logo-preview-img" src="./static/images/logo.png" alt="商店LOGO預覽">
                </div>
                
                <div class="form-group">
                    <label for="logo-upload">商店LOGO</label>
                    <div class="logo-upload">
                        <input type="file" id="logo-upload" accept="image/*" style="display: none;">
                        <button type="button" class="logo-upload-btn" id="logo-upload-trigger">上傳LOGO</button>
                    </div>
                </div>
                
                <div class="form-group">
                    <label for="store-name">商店/品牌名稱</label>
                    <input type="text" id="store-name" placeholder="請輸入商店或品牌名稱" required>
                </div>
                
                <div class="form-group">
                    <label for="store-name">業務類型</label>
                    <select id='operateType'>
                        <option value='computer'>網吧/網咖</option>
                        <option value='hotel'>酒店/旅館</option>
                        <option value='gym'>健身房</option>
                    </select>
                </div>

                <div class="form-group">
                    <label for="admin-account">管理員帳戶</label>
                    <input type="text" id="admin-account" placeholder="請輸入管理員帳戶" required>
                </div>
                
                <div class="form-group">
                    <label for="admin-password">管理員密碼</label>
                    <div class="password-container">
                        <input type="password" id="admin-password" placeholder="請輸入管理員密碼" required>
                        <button type="button" class="toggle-password" id="toggle-password">顯示</button>
                    </div>
                </div>
                
                <button type="submit" class="submit-btn" id="submit-btn">建立商店</button>
                
                <div class="loading" id="loading">
                    <div class="spinner"></div>
                    <p>正在建立您的商店，請稍候...</p>
                </div>
                
                <div class="success-message" id="success-message">
                    <p>✅ 商店建立成功！即將為您重新導向...</p>
                </div>
                
                <div class="error-message" id="error-message">
                    <p>❌ 商店建立失敗，請稍後再試</p>
                </div>
            </form>
        </div>
    </div>

    <script>
        document.addEventListener('DOMContentLoaded', function() {
            // 元素引用
            const form = document.getElementById('store-setup-form');
            const submitBtn = document.getElementById('submit-btn');
            const loading = document.getElementById('loading');
            const successMessage = document.getElementById('success-message');
            const errorMessage = document.getElementById('error-message');
            const logoUpload = document.getElementById('logo-upload');
            const logoUploadTrigger = document.getElementById('logo-upload-trigger');
            const logoPreviewImg = document.getElementById('logo-preview-img');
            const togglePasswordBtn = document.getElementById('toggle-password');
            const passwordInput = document.getElementById('admin-password');
            
            // 上傳LOGO觸發
            logoUploadTrigger.addEventListener('click', function() {
                logoUpload.click();
            });
            
            // 預覽上傳的LOGO
            logoUpload.addEventListener('change', function(e) {
                const file = e.target.files[0];
                if (file) {
                    const reader = new FileReader();
                    reader.onload = function(e) {
                        logoPreviewImg.src = e.target.result;
                    };
                    reader.readAsDataURL(file);
                }
            });
            
            // 切換密碼顯示
            togglePasswordBtn.addEventListener('click', function() {
                if (passwordInput.type === 'password') {
                    passwordInput.type = 'text';
                    togglePasswordBtn.textContent = '隱藏';
                } else {
                    passwordInput.type = 'password';
                    togglePasswordBtn.textContent = '顯示';
                }
            });
            
            // 表單提交處理
            form.addEventListener('submit', function(e) {
                e.preventDefault();
                
                // 禁用表單和按鈕
                submitBtn.disabled = true;
                const inputs = form.querySelectorAll('input');
                inputs.forEach(input => input.disabled = true);
                
                // 顯示加載狀態
                loading.style.display = 'block';
                successMessage.style.display = 'none';
                errorMessage.style.display = 'none';
                
                // 收集表單數據
                const formData = new FormData();
                formData.append('store_name', document.getElementById('store-name').value);
                formData.append('operateType', document.getElementById('operateType').value);
                formData.append('admin_account', document.getElementById('admin-account').value);
                formData.append('admin_password', document.getElementById('admin-password').value);
                
                // 如果有上傳LOGO，添加到FormData
                if (logoUpload.files[0]) {
                    formData.append('store_logo', logoUpload.files[0]);
                }
                
                // 發送到Flask後端
                fetch('/setup', {
                    method: 'POST',
                    body: formData
                })
                .then(response => response.json())
                .then(data => {
                    // 隱藏加載狀態
                    loading.style.display = 'none';
                    
                    if (data.success) {
                        // 顯示成功訊息
                        successMessage.style.display = 'block';
                        
                        // 重定向到管理後台
                        setTimeout(function() {
                            // window.location.href = data.redirect_url || '/admin';
                            alert('已經建立好了，現在可以關掉這個8790 web server,可以按 control/command +c 結束運行。');
                        }, 2000);
                    } else {
                        // 顯示錯誤訊息
                        errorMessage.style.display = 'block';
                        errorMessage.querySelector('p').textContent = '❌ ' + (data.message || '商店建立失敗，請稍後再試');
                        
                        // 重新啟用表單
                        submitBtn.disabled = false;
                        inputs.forEach(input => input.disabled = false);
                    }
                })
                .catch(error => {
                    // 隱藏加載狀態
                    loading.style.display = 'none';
                    
                    // 顯示錯誤訊息
                    errorMessage.style.display = 'block';
                    errorMessage.querySelector('p').textContent = '❌ 網路錯誤，請檢查連線後再試';
                    
                    // 重新啟用表單
                    submitBtn.disabled = false;
                    inputs.forEach(input => input.disabled = false);
                    
                    console.error('Error:', error);
                });
            });
        });
    </script>
</body>
</html>
    """

@app.route('/setup', methods=['POST'])
def setup_store():
    try:
        # 獲取表單數據
        store_name = request.form.get('store_name')
        store_type = request.form.get('operateType')
        admin_account = request.form.get('admin_account')
        admin_password = request.form.get('admin_password')
        store_logo = request.files.get('store_logo')
        
        # 驗證必填字段
        if not all([store_name, admin_account, admin_password]):
            return jsonify({
                'success': False,
                'message': '請填寫所有必填字段'
            }), 400
        
        # 處理LOGO上傳（如果有）
        logo_filename = None
        if store_logo and store_logo.filename:
            # 這裡可以保存文件到服務器
            logo_filename = f"logo_{store_name}_{store_logo.filename}"
            store_logo.save(f'./static/images/{logo_filename}')
        
        obj = {
            "storeName": store_name,
            "storeType": "健身房" if store_type == 'gym' else '酒店' if store_type == 'hotel' else '網吧' ,
            "storeLogo": store_logo if store_logo else "./static/images/logo.png",
            "admin": admin_account,
            "adminPw": admin_password
        }
        寫入(obj)
        
        from time import sleep
        sleep(5)
        
        # 返回成功響應
        return jsonify({
            'success': True,
            'message': '商店建立成功',
            'redirect_url': '/admin/dashboard',  # 重定向URL
            'store_data': {
                'name': store_name,
                'admin_account': admin_account,
                'logo': logo_filename
            }
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'伺服器錯誤: {str(e)}'
        }), 500

app.run(port=8790)