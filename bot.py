from telebot import TeleBot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from logic import DatabaseManager, hide_img
import schedule
import threading
import time
from config import DATABASE
import os, sqlite3
bot = TeleBot("8099111442:AAHtXV6uxzmus4RCQlHYoMO0VCoKe_EgTGQ")
manager = DatabaseManager(DATABASE)

def gen_markup(id):
    markup = InlineKeyboardMarkup()
    markup.row_width = 1
    markup.add(InlineKeyboardButton("Получить!", callback_data=str(id)))
    return markup

def send_message():
    try:
        prize_data = manager.get_random_prize()
        if prize_data is None:
            print("Нет доступных призов!")
            return
        
        prize_id, img, used = prize_data[:3]  # prize_id, image, used
        manager.mark_prize_used(prize_id)
        
        # Создаем скрытое изображение, если его нет
        if not os.path.exists(f'hidden_img/{img}'):
            hide_img(img)
        
        users = manager.get_users()
        if not users:
            print("Нет зарегистрированных пользователей!")
            return
            
        for user in users:
            try:
                with open(f'hidden_img/{img}', 'rb') as photo:
                    bot.send_photo(user, photo, reply_markup=gen_markup(id=prize_id))
            except Exception as e:
                print(f"Ошибка отправки пользователю {user}: {e}")
    except Exception as e:
        print(f"Ошибка в send_message: {e}")

def schedule_thread():
    schedule.every().minute.do(send_message)
    while True:
        schedule.run_pending()
        time.sleep(1)

@bot.message_handler(commands=['start'])
def handle_start(message):
    user_id = message.chat.id
    users = manager.get_users()
    if user_id in users:
        bot.reply_to(message, "Ты уже зарегистрирован!")
    else:
        manager.add_user(user_id, message.from_user.username)
        bot.reply_to(message, """Привет! Добро пожаловать! 
Тебя успешно зарегистрировали!
Каждый час тебе будут приходить новые картинки и у тебя будет шанс их получить!
Для этого нужно быстрее всех нажать на кнопку 'Получить!'

Только три первых пользователя получат картинку!)""")

@bot.message_handler(commands=['rating'])
def handle_rating(message):
    res = manager.get_rating()
    if not res:
        bot.send_message(message.chat.id, "Рейтинг пока пуст!")
        return
    
    res = [f'| @{x[0]:<11} | {x[1]:<11} |\n{"_"*26}' for x in res]
    res = '\n'.join(res)
    res = f'|USER_NAME    |COUNT_PRIZE|\n{"_"*26}\n' + res
    bot.send_message(message.chat.id, f"```\n{res}\n```", parse_mode='Markdown')

@bot.message_handler(commands=['get_win_img'])
def get_my_score(message):
    user_id = message.chat.id
    res = manager.get_winners_img(user_id)
    if not res:
        bot.send_message(message.chat.id, "У вас пока нет выигранных картинок!")
        return
    
    # Отправляем первую выигранную картинку
    for img_tuple in res[:5]:  # Ограничиваем количество отправляемых изображений
        img = img_tuple[0]
        try:
            with open(f'img/{img}', 'rb') as photo:
                bot.send_photo(user_id, photo, caption="Ваша выигранная картинка!")
        except Exception as e:
            bot.send_message(user_id, f"Ошибка при загрузке картинки {img}")

@bot.callback_query_handler(func=lambda call: True)
def callback_query(call):
    prize_id = int(call.data)
    user_id = call.message.chat.id

    if manager.get_winners_count(prize_id) < 3:
        res = manager.add_winner(user_id, prize_id)
        if res:
            img = manager.get_prize_img(prize_id)
            if img:
                try:
                    with open(f'img/{img}', 'rb') as photo:
                        bot.send_photo(user_id, photo, caption="Поздравляем! Ты получил картинку!")
                except Exception as e:
                    bot.send_message(user_id, f"Ошибка: {e}")
            else:
                bot.send_message(user_id, "Ошибка: изображение не найдено!")
        else:
            bot.send_message(user_id, 'Ты уже получал эту картинку!')
    else:
        bot.send_message(user_id, "К сожалению, ты не успел получить картинку! Попробуй в следующий раз!)")

def polling_thread():
    bot.polling(none_stop=True, interval=0)

if __name__ == '__main__':
    # Создаем необходимые директории
    os.makedirs('img', exist_ok=True)
    os.makedirs('hidden_img', exist_ok=True)
    
    # Инициализация базы данных
    manager.create_tables()
    
    # Загрузка призов, если они есть в папке img
    prizes_img = os.listdir('img')
    if prizes_img:
        # Проверяем, есть ли уже призы в базе
        conn = sqlite3.connect(DATABASE)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM prizes")
        count = cur.fetchone()[0]
        conn.close()
        
        if count == 0:
            data = [(x,) for x in prizes_img]
            manager.add_prize(data)
            print(f"Добавлено {len(data)} призов")
        else:
            print(f"В базе уже есть {count} призов")
    else:
        print("Внимание: папка 'img' пуста! Добавьте изображения в папку 'img'")

    # Запуск потоков
    polling_thread_obj = threading.Thread(target=polling_thread, daemon=True)
    schedule_thread_obj = threading.Thread(target=schedule_thread, daemon=True)

    polling_thread_obj.start()
    schedule_thread_obj.start()
    
    # Держим главный поток активным
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Бот остановлен")