from flask import Flask
from threading import Thread

app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is Alive and Running!"

def run():
    # المنصة تحتاج إلى بورت لكي تعمل، 8080 هو البورت الافتراضي
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.start()