import threading
import time
from flask import Flask, render_template, request, jsonify
from ozon_api import collect_products_until_upsell, ozon_for, check_sellers, get_captcha_status, set_captcha_resolved
from spreadsheets import google_add
import asyncio
import logging

app = Flask(__name__)

# Глобальные переменные для управления процессом
current_thread = None
stop_process = False
process_status = {
    "running": False,
    "current_step": "Готов к запуску",
    "progress": 0,
    "found_products": 0,
    "processed_sellers": 0,
    "captcha_detected": False
}

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def run_ozon_scraping(brand="Dazle"):
    global stop_process, process_status, current_thread
    
    try:
        process_status["running"] = True
        process_status["current_step"] = "Начинаем сбор товаров..."
        process_status["progress"] = 5
        process_status["captcha_detected"] = False
        
        # Сбор товаров
        if stop_process:
            return
        
        list_links = collect_products_until_upsell(brand=brand)
        process_status["found_products"] = len(list_links)
        process_status["current_step"] = f"Найдено {len(list_links)} товаров. Получаем информацию о продавцах..."
        process_status["progress"] = 30
        
        if stop_process:
            return
        
        # Получение информации о продавцах
        list_sellers = ozon_for(list_links=list_links)
        process_status["processed_sellers"] = len(list_sellers)
        process_status["current_step"] = "Проверяем продавцов..."
        process_status["progress"] = 70
        
        if stop_process:
            return
        
        # Проверка продавцов
        google_add(sellers_data=list_sellers, target_brand=brand)
        asyncio.run(check_sellers(brand=brand, list_sellers=list_sellers))
        process_status["current_step"] = "Процесс завершен!"
        process_status["progress"] = 100
        
    except Exception as e:
        logger.error(f"Ошибка в процессе: {e}")
        process_status["current_step"] = f"Ошибка: {str(e)}"
        process_status["progress"] = 0
    finally:
        process_status["running"] = False
        current_thread = None

@app.route('/')
def index():
    return '''
    <!DOCTYPE html>
    <html lang="ru">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Ozon API - Парсер товаров</title>
        <style>
            body {
                font-family: Arial, sans-serif;
                max-width: 800px;
                margin: 0 auto;
                padding: 20px;
                background-color: #f5f5f5;
            }
            .container {
                background: white;
                padding: 30px;
                border-radius: 10px;
                box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            }
            h1 {
                color: #333;
                text-align: center;
                margin-bottom: 30px;
            }
            .form-group {
                margin-bottom: 20px;
            }
            label {
                display: block;
                margin-bottom: 5px;
                font-weight: bold;
                color: #555;
            }
            input[type="text"] {
                width: 100%;
                padding: 10px;
                border: 2px solid #ddd;
                border-radius: 5px;
                font-size: 16px;
                box-sizing: border-box;
            }
            input[type="text"]:focus {
                border-color: #4CAF50;
                outline: none;
            }
            .btn {
                padding: 12px 25px;
                margin: 5px;
                border: none;
                border-radius: 5px;
                cursor: pointer;
                font-size: 16px;
                transition: background-color 0.3s;
            }
            .btn-start {
                background-color: #4CAF50;
                color: white;
            }
            .btn-start:hover {
                background-color: #45a049;
            }
            .btn-start:disabled {
                background-color: #cccccc;
                cursor: not-allowed;
            }
            .btn-stop {
                background-color: #f44336;
                color: white;
            }
            .btn-stop:hover {
                background-color: #da190b;
            }
            .btn-stop:disabled {
                background-color: #cccccc;
                cursor: not-allowed;
            }
            .btn-captcha {
                background-color: #ff9800;
                color: white;
            }
            .btn-captcha:hover {
                background-color: #f57c00;
            }
            .captcha-alert {
                margin-top: 20px;
                padding: 15px;
                border-radius: 5px;
                background-color: #fff3cd;
                border: 1px solid #ffeaa7;
                border-left: 4px solid #ff9800;
                display: none;
            }
            .captcha-alert.show {
                display: block;
            }
            .status {
                margin-top: 20px;
                padding: 15px;
                border-radius: 5px;
                background-color: #e8f5e8;
                border-left: 4px solid #4CAF50;
            }
            .status.error {
                background-color: #ffe8e8;
                border-left-color: #f44336;
            }
            .progress-container {
                margin-top: 20px;
            }
            .progress-bar {
                width: 100%;
                height: 20px;
                background-color: #f0f0f0;
                border-radius: 10px;
                overflow: hidden;
            }
            .progress-fill {
                height: 100%;
                background-color: #4CAF50;
                transition: width 0.3s ease;
                width: 0%;
            }
            .stats {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                gap: 15px;
                margin-top: 20px;
            }
            .stat-card {
                background: #f8f9fa;
                padding: 15px;
                border-radius: 8px;
                text-align: center;
                border: 1px solid #e9ecef;
            }
            .stat-number {
                font-size: 24px;
                font-weight: bold;
                color: #333;
            }
            .stat-label {
                color: #666;
                margin-top: 5px;
            }
            .warning-icon {
                color: #ff9800;
                font-size: 18px;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🛒 Ozon API - Парсер товаров</h1>
            
            <div class="form-group">
                <label for="brand">Бренд для поиска:</label>
                <input type="text" id="brand" value="Dazle" placeholder="Введите название бренда">
            </div>
            
            <div class="form-group">
                <button id="startBtn" class="btn btn-start" onclick="startProcess()">▶️ Начать сбор</button>
                <button id="stopBtn" class="btn btn-stop" onclick="stopProcess()" disabled>⏹️ Остановить</button>
                <button id="captchaBtn" class="btn btn-captcha" onclick="resolveCaptcha()" style="display: none;">✅ Капча решена</button>
            </div>
            
            <div id="captchaAlert" class="captcha-alert">
                <span class="warning-icon">⚠️</span>
                <strong>Обнаружена капча!</strong><br>
                Пожалуйста, решите капчу в браузере и нажмите кнопку "Капча решена" когда закончите.
                <br><small>Максимальное время ожидания: 10 минут</small>
            </div>
            
            <div class="progress-container">
                <div class="progress-bar">
                    <div class="progress-fill" id="progressFill"></div>
                </div>
            </div>
            
            <div id="status" class="status">
                <div id="statusText">Готов к запуску</div>
            </div>
            
            <div class="stats">
                <div class="stat-card">
                    <div class="stat-number" id="foundProducts">0</div>
                    <div class="stat-label">Найдено товаров</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number" id="processedSellers">0</div>
                    <div class="stat-label">Обработано продавцов</div>
                </div>
            </div>
        </div>

        <script>
            let statusInterval;

            function updateStatus() {
                fetch('/status')
                    .then(response => response.json())
                    .then(data => {
                        document.getElementById('statusText').textContent = data.current_step;
                        document.getElementById('progressFill').style.width = data.progress + '%';
                        document.getElementById('foundProducts').textContent = data.found_products;
                        document.getElementById('processedSellers').textContent = data.processed_sellers;
                        
                        // Обновляем статус выполнения
                        const statusDiv = document.getElementById('status');
                        if (data.current_step.includes('Ошибка')) {
                            statusDiv.className = 'status error';
                        } else {
                            statusDiv.className = 'status';
                        }
                        
                        // Управление кнопками
                        document.getElementById('startBtn').disabled = data.running;
                        document.getElementById('stopBtn').disabled = !data.running;
                        
                        // Показываем/скрываем кнопку капчи и алерт
                        if (data.captcha_detected) {
                            document.getElementById('captchaAlert').classList.add('show');
                            document.getElementById('captchaBtn').style.display = 'inline-block';
                        } else {
                            document.getElementById('captchaAlert').classList.remove('show');
                            document.getElementById('captchaBtn').style.display = 'none';
                        }
                        
                        if (!data.running && statusInterval) {
                            clearInterval(statusInterval);
                            statusInterval = null;
                        }
                    })
                    .catch(error => {
                        console.error('Ошибка получения статуса:', error);
                    });
            }

            function startProcess() {
                const brand = document.getElementById('brand').value;
                
                fetch('/start', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({brand: brand})
                })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        statusInterval = setInterval(updateStatus, 1000);
                        updateStatus();
                    } else {
                        alert('Ошибка: ' + data.error);
                    }
                })
                .catch(error => {
                    console.error('Ошибка:', error);
                    alert('Ошибка запуска процесса');
                });
            }

            function stopProcess() {
                fetch('/stop', {method: 'POST'})
                    .then(response => response.json())
                    .then(data => {
                        if (data.success) {
                            console.log('Процесс остановлен');
                        }
                    })
                    .catch(error => {
                        console.error('Ошибка остановки:', error);
                    });
            }
            
            function resolveCaptcha() {
                fetch('/captcha-resolved', {method: 'POST'})
                    .then(response => response.json())
                    .then(data => {
                        if (data.success) {
                            console.log('Капча помечена как решенная');
                        }
                    })
                    .catch(error => {
                        console.error('Ошибка:', error);
                    });
            }

            // Обновляем статус при загрузке страницы
            updateStatus();
        </script>
    </body>
    </html>
    '''

@app.route('/start', methods=['POST'])
def start_scraping():
    global current_thread, stop_process, process_status
    
    if process_status["running"]:
        return jsonify({"success": False, "error": "Процесс уже выполняется"})
    
    data = request.get_json()
    brand = data.get('brand', 'Dazle')
    
    # Сброс флага остановки
    stop_process = False
    
    # Сброс статуса
    process_status = {
        "running": True,
        "current_step": "Инициализация...",
        "progress": 0,
        "found_products": 0,
        "processed_sellers": 0,
        "captcha_detected": False
    }
    
    # Запуск в отдельном потоке
    current_thread = threading.Thread(target=run_ozon_scraping, args=(brand,))
    current_thread.daemon = True
    current_thread.start()
    
    return jsonify({"success": True})

@app.route('/stop', methods=['POST'])
def stop_scraping():
    global stop_process
    
    stop_process = True
    return jsonify({"success": True})

@app.route('/captcha-resolved', methods=['POST'])
def captcha_resolved():
    try:
        set_captcha_resolved()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/status')
def get_status():
    # Обновляем статус капчи
    process_status["captcha_detected"] = get_captcha_status()
    return jsonify(process_status)
