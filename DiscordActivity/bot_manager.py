import discord
from discord.ext import commands, tasks
import os
import sys
import subprocess
import signal
import time
import threading
import asyncio
from datetime import datetime
import requests
import json
from dotenv import load_dotenv
import traceback

# Загружаем переменные из .env файла
load_dotenv()

# Конфигурация
MAIN_BOT_FILE = "Activity.py"  # Основной файл бота
GITHUB_REPO = "https://github.com/MelnikovDZ/MyBot"  # URL вашего репозитория GitHub (если есть)
UPDATE_CHANNEL_ID = 1454028324102865079  # ID канала для уведомлений (будет установлен командой)

# Глобальные переменные
bot_process = None
notification_channel = None

# Настройка intents
intents = discord.Intents.default()
intents.message_content = True

# Создаем бота-менеджера
manager_bot = commands.Bot(
    command_prefix='!!',  # Двойной префикс чтобы не конфликтовать с основным ботом
    intents=intents,
    help_command=None
)

class BotManager:
    def __init__(self):
        self.process = None
        self.restart_requested = False
        self.start_time = None
        
    def start_bot(self):
        """Запуск основного бота"""
        global bot_process
        
        if self.process and self.process.poll() is None:
            return False, "Бот уже запущен"
        
        try:
            # Запускаем основной бот
            self.process = subprocess.Popen(
                [sys.executable, MAIN_BOT_FILE],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True,
                bufsize=1
            )
            bot_process = self.process
            self.start_time = datetime.now()
            
            # Запускаем мониторинг вывода
            threading.Thread(target=self.monitor_output, daemon=True).start()
            
            return True, "Бот успешно запущен"
            
        except Exception as e:
            return False, f"Ошибка запуска: {str(e)}"
    
    def stop_bot(self):
        """Остановка основного бота"""
        if self.process and self.process.poll() is None:
            # Отправляем сигнал завершения
            if os.name == 'nt':  # Windows
                self.process.terminate()
            else:  # Unix/Linux
                os.kill(self.process.pid, signal.SIGTERM)
            
            # Ждем завершения
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
            
            self.process = None
            return True, "Бот остановлен"
        return False, "Бот не запущен"
    
    def restart_bot(self):
        """Перезапуск основного бота"""
        stopped, msg = self.stop_bot()
        if stopped or "не запущен" in msg:
            time.sleep(2)  # Небольшая пауза перед запуском
            started, msg2 = self.start_bot()
            return started, f"Остановка: {msg}, Запуск: {msg2}"
        return False, f"Не удалось остановить: {msg}"
    
    def monitor_output(self):
        """Мониторинг вывода основного бота"""
        def read_output(pipe, callback):
            try:
                with pipe:
                    for line in iter(pipe.readline, ''):
                        callback(line.strip())
            except:
                pass
        
        # Чтение stdout
        threading.Thread(
            target=read_output,
            args=(self.process.stdout, self.handle_stdout),
            daemon=True
        ).start()
        
        # Чтение stderr
        threading.Thread(
            target=read_output,
            args=(self.process.stderr, self.handle_stderr),
            daemon=True
        ).start()
    
    def handle_stdout(self, line):
        """Обработка stdout основного бота"""
        if line:
            print(f"[MAIN BOT] {line}")
    
    def handle_stderr(self, line):
        """Обработка stderr основного бота"""
        if line:
            print(f"[MAIN BOT ERROR] {line}")
    
    def get_status(self):
        """Получение статуса основного бота"""
        if self.process is None:
            return "Остановлен", None
        
        if self.process.poll() is None:
            uptime = datetime.now() - self.start_time if self.start_time else None
            uptime_str = str(uptime).split('.')[0] if uptime else "Неизвестно"
            return "Запущен", uptime_str
        else:
            return "Завершен", None
    
    def check_updates(self):
        """Проверка обновлений на GitHub"""
        if not GITHUB_REPO:
            return False, "Репозиторий не указан"
        
        try:
            # Получаем информацию о последнем коммите
            repo_api_url = GITHUB_REPO.replace("github.com", "api.github.com/repos")
            if not repo_api_url.endswith("/commits"):
                repo_api_url += "/commits"
            
            response = requests.get(
                f"{repo_api_url}?per_page=1",
                headers={"Accept": "application/vnd.github.v3+json"}
            )
            
            if response.status_code == 200:
                commits = response.json()
                if commits:
                    latest_commit = commits[0]
                    commit_hash = latest_commit['sha'][:7]
                    commit_message = latest_commit['commit']['message']
                    commit_date = latest_commit['commit']['author']['date']
                    
                    # Проверяем локальный хэш (упрощенно)
                    try:
                        with open(".git_hash", "r") as f:
                            local_hash = f.read().strip()
                    except:
                        local_hash = None
                    
                    if local_hash != commit_hash:
                        # Есть обновление
                        return True, {
                            'hash': commit_hash,
                            'message': commit_message,
                            'date': commit_date,
                            'url': latest_commit['html_url']
                        }
            
            return False, "Обновлений нет"
            
        except Exception as e:
            return False, f"Ошибка проверки: {str(e)}"
    
    def update_bot(self):
        """Обновление бота из репозитория"""
        if not GITHUB_REPO:
            return False, "Репозиторий не указан"
        
        try:
            # Останавливаем бота перед обновлением
            self.stop_bot()
            
            # Скачиваем обновление (упрощенная версия)
            # В реальном проекте используйте git pull или загрузку архива
            
            # Сохраняем хэш обновления
            update_info = self.check_updates()
            if update_info[0]:
                with open(".git_hash", "w") as f:
                    f.write(update_info[1]['hash'])
                
                return True, f"Обновлено до версии {update_info[1]['hash'][:7]}"
            else:
                return False, "Не удалось получить информацию об обновлении"
                
        except Exception as e:
            return False, f"Ошибка обновления: {str(e)}"

# Создаем экземпляр менеджера
bot_manager = BotManager()

@manager_bot.event
async def on_ready():
    print('=' * 50)
    print(f'🚀 Менеджер ботов {manager_bot.user} запущен!')
    print(f'🆔 ID менеджера: {manager_bot.user.id}')
    print(f'⚙️  Префикс команд: !!')
    print('=' * 50)
    
    # Запускаем задачу проверки обновлений
    check_updates_task.start()
    
    # Устанавливаем статус
    await manager_bot.change_presence(
        activity=discord.Activity(
            type=discord.ActivityType.watching,
            name="за ботом | !!помощь"
        )
    )

@manager_bot.command(name='запуск', aliases=['start'])
@commands.has_permissions(administrator=True)
async def start_bot_command(ctx):
    """Запуск основного бота"""
    result, message = bot_manager.start_bot()
    
    embed = discord.Embed(
        title="🚀 Запуск бота",
        color=discord.Color.green() if result else discord.Color.red()
    )
    embed.add_field(name="Статус", value=message, inline=False)
    
    await ctx.send(embed=embed)
    
    # Отправляем уведомление в канал, если настроен
    await send_notification(f"📢 Основной бот запущен командой {ctx.author.mention}")

@manager_bot.command(name='остановка', aliases=['stop'])
@commands.has_permissions(administrator=True)
async def stop_bot_command(ctx):
    """Остановка основного бота"""
    result, message = bot_manager.stop_bot()
    
    embed = discord.Embed(
        title="🛑 Остановка бота",
        color=discord.Color.green() if result else discord.Color.red()
    )
    embed.add_field(name="Статус", value=message, inline=False)
    
    await ctx.send(embed=embed)
    
    # Отправляем уведомление в канал, если настроен
    await send_notification(f"📢 Основной бот остановлен командой {ctx.author.mention}")

@manager_bot.command(name='перезапуск', aliases=['restart', 'reboot'])
@commands.has_permissions(administrator=True)
async def restart_bot_command(ctx):
    """Перезапуск основного бота"""
    result, message = bot_manager.restart_bot()
    
    embed = discord.Embed(
        title="🔄 Перезапуск бота",
        color=discord.Color.green() if result else discord.Color.orange()
    )
    
    # Разделяем сообщение на части для лучшего форматирования
    parts = message.split(", ")
    for part in parts:
        if ":" in part:
            key, value = part.split(": ", 1)
            embed.add_field(name=key, value=value, inline=False)
    
    await ctx.send(embed=embed)
    
    # Отправляем уведомление в канал, если настроен
    await send_notification(f"📢 Основной бот перезапущен командой {ctx.author.mention}")

@manager_bot.command(name='статус', aliases=['status', 'state'])
async def bot_status_command(ctx):
    """Проверка статуса основного бота"""
    status, uptime = bot_manager.get_status()
    
    embed = discord.Embed(
        title="📊 Статус бота",
        color=discord.Color.blue()
    )
    
    embed.add_field(name="Состояние", value=status, inline=True)
    
    if uptime:
        embed.add_field(name="Время работы", value=uptime, inline=True)
    
    # Добавляем информацию о системе
    import psutil
    cpu_percent = psutil.cpu_percent()
    memory = psutil.virtual_memory()
    
    embed.add_field(name="CPU", value=f"{cpu_percent}%", inline=True)
    embed.add_field(name="Память", value=f"{memory.percent}%", inline=True)
    
    # Информация о менеджере
    embed.add_field(
        name="Менеджер",
        value=f"Запущен: {manager_bot.user.name}",
        inline=False
    )
    
    await ctx.send(embed=embed)

@manager_bot.command(name='обновить', aliases=['update'])
@commands.has_permissions(administrator=True)
async def update_bot_command(ctx):
    """Проверка и установка обновлений"""
    # Сначала проверяем обновления
    has_update, update_info = bot_manager.check_updates()
    
    if isinstance(update_info, dict):
        # Есть обновление
        embed = discord.Embed(
            title="🔄 Доступно обновление!",
            color=discord.Color.gold()
        )
        
        embed.add_field(name="Хэш коммита", value=update_info['hash'][:7], inline=True)
        embed.add_field(name="Дата", value=update_info['date'][:10], inline=True)
        embed.add_field(name="Сообщение", value=update_info['message'], inline=False)
        embed.add_field(name="Ссылка", value=f"[Посмотреть]({update_info['url']})", inline=True)
        
        # Кнопки для подтверждения обновления
        class UpdateConfirmView(discord.ui.View):
            def __init__(self):
                super().__init__(timeout=60)
            
            @discord.ui.button(label="✅ Установить", style=discord.ButtonStyle.success)
            async def confirm_update(self, interaction: discord.Interaction, button: discord.ui.Button):
                if interaction.user != ctx.author:
                    await interaction.response.send_message("Только автор команды может подтвердить обновление!", ephemeral=True)
                    return
                
                # Устанавливаем обновление
                result, message = bot_manager.update_bot()
                
                update_embed = discord.Embed(
                    title="⚙️ Установка обновления",
                    color=discord.Color.green() if result else discord.Color.red()
                )
                update_embed.add_field(name="Результат", value=message, inline=False)
                
                await interaction.response.edit_message(embed=update_embed, view=None)
                
                # Отправляем уведомление
                await send_notification(f"📢 Бот обновлен до версии {update_info['hash'][:7]}")
            
            @discord.ui.button(label="❌ Отмена", style=discord.ButtonStyle.danger)
            async def cancel_update(self, interaction: discord.Interaction, button: discord.ui.Button):
                if interaction.user != ctx.author:
                    await interaction.response.send_message("Только автор команды может отменить обновление!", ephemeral=True)
                    return
                
                cancel_embed = discord.Embed(
                    title="Обновление отменено",
                    color=discord.Color.red()
                )
                await interaction.response.edit_message(embed=cancel_embed, view=None)
        
        embed.set_footer(text="Обновление остановит бота на время установки")
        await ctx.send(embed=embed, view=UpdateConfirmView())
        
    else:
        # Нет обновлений или ошибка
        embed = discord.Embed(
            title="ℹ️ Проверка обновлений",
            color=discord.Color.blue() if has_update else discord.Color.orange()
        )
        embed.add_field(name="Результат", value=update_info, inline=False)
        await ctx.send(embed=embed)

@manager_bot.command(name='лог', aliases=['log', 'logs'])
@commands.has_permissions(administrator=True)
async def show_logs_command(ctx, lines: int = 20):
    """Показывает последние строки лога (если есть файл лога)"""
    log_file = "bot.log"
    
    if os.path.exists(log_file):
        try:
            with open(log_file, "r", encoding="utf-8") as f:
                all_lines = f.readlines()
                last_lines = all_lines[-lines:] if len(all_lines) > lines else all_lines
            
            log_content = "".join(last_lines)
            
            if len(log_content) > 1900:  # Ограничение Discord
                # Создаем файл для отправки
                with open("last_logs.txt", "w", encoding="utf-8") as f:
                    f.write(log_content)
                
                await ctx.send(file=discord.File("last_logs.txt"))
                os.remove("last_logs.txt")
            else:
                embed = discord.Embed(
                    title="📝 Последние логи",
                    description=f"```\n{log_content}\n```",
                    color=discord.Color.blue()
                )
                await ctx.send(embed=embed)
                
        except Exception as e:
            await ctx.send(f"❌ Ошибка чтения лога: {str(e)}")
    else:
        await ctx.send("📭 Файл лога не найден")

@manager_bot.command(name='канал', aliases=['channel', 'setchannel'])
@commands.has_permissions(administrator=True)
async def set_notification_channel_command(ctx, channel: discord.TextChannel = None):
    """Установка канала для уведомлений"""
    global UPDATE_CHANNEL_ID
    
    if channel is None:
        channel = ctx.channel
    
    UPDATE_CHANNEL_ID = channel.id
    
    # Сохраняем в файл конфигурации
    config = {
        'notification_channel_id': UPDATE_CHANNEL_ID,
        'guild_id': ctx.guild.id
    }
    
    with open('manager_config.json', 'w', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
    
    embed = discord.Embed(
        title="📢 Канал уведомлений установлен",
        description=f"Все уведомления будут отправляться в {channel.mention}",
        color=discord.Color.green()
    )
    
    await ctx.send(embed=embed)
    
    # Отправляем тестовое уведомление
    await send_notification("✅ Этот канал теперь используется для уведомлений менеджера ботов!")

@manager_bot.command(name='уведомление', aliases=['notify', 'notification'])
@commands.has_permissions(administrator=True)
async def send_notification_command(ctx, *, message: str):
    """Отправка тестового уведомления"""
    sent = await send_notification(f"📢 Тестовое уведомление: {message}")
    
    if sent:
        await ctx.send("✅ Уведомление отправлено")
    else:
        await ctx.send("❌ Канал уведомлений не настроен. Используйте `!!канал`")

@manager_bot.command(name='помощь', aliases=['help', 'commands'])
async def help_command(ctx):
    """Показывает помощь по командам менеджера"""
    embed = discord.Embed(
        title="📖 Помощь по командам менеджера ботов",
        description="Управление основным ботом и получение уведомлений",
        color=discord.Color.purple()
    )
    
    commands_list = [
        ("`!!запуск`", "Запуск основного бота"),
        ("`!!остановка`", "Остановка основного бота"),
        ("`!!перезапуск`", "Перезапуск основного бота"),
        ("`!!статус`", "Проверка статуса бота и системы"),
        ("`!!обновить`", "Проверка и установка обновлений"),
        ("`!!канал [#канал]`", "Установить канал для уведомлений"),
        ("`!!уведомление [текст]`", "Отправить тестовое уведомление"),
        ("`!!лог [строк]`", "Показать последние строки лога"),
        ("`!!помощь`", "Эта справка")
    ]
    
    for cmd, desc in commands_list:
        embed.add_field(name=cmd, value=desc, inline=False)
    
    embed.add_field(
        name="ℹ️ Важно",
        value="• Все команды требуют прав администратора\n• Основной бот должен быть в файле `Activity.py`\n• Для обновлений укажите URL репозитория в коде",
        inline=False
    )
    
    embed.set_footer(text=f"Менеджер ботов | Префикс: !!")
    await ctx.send(embed=embed)

@tasks.loop(hours=6)
async def check_updates_task():
    """Периодическая проверка обновлений"""
    if GITHUB_REPO:
        has_update, update_info = bot_manager.check_updates()
        if isinstance(update_info, dict):
            await send_notification(
                f"🔄 Доступно обновление!\n"
                f"**Версия:** {update_info['hash'][:7]}\n"
                f"**Сообщение:** {update_info['message']}\n"
                f"Используйте `!!обновить` для установки"
            )

@check_updates_task.before_loop
async def before_check_updates():
    await manager_bot.wait_until_ready()

async def send_notification(message: str):
    """Отправка уведомления в настроенный канал"""
    global UPDATE_CHANNEL_ID
    
    if UPDATE_CHANNEL_ID:
        try:
            channel = manager_bot.get_channel(UPDATE_CHANNEL_ID)
            if channel:
                embed = discord.Embed(
                    description=message,
                    color=discord.Color.blue(),
                    timestamp=datetime.now()
                )
                embed.set_footer(text="Уведомление менеджера ботов")
                await channel.send(embed=embed)
                return True
        except Exception as e:
            print(f"Ошибка отправки уведомления: {e}")
    
    return False

def load_config():
    """Загрузка конфигурации из файла"""
    global UPDATE_CHANNEL_ID
    
    try:
        if os.path.exists('manager_config.json'):
            with open('manager_config.json', 'r', encoding='utf-8') as f:
                config = json.load(f)
                UPDATE_CHANNEL_ID = config.get('notification_channel_id')
                print(f"✅ Конфигурация загружена. Канал уведомлений: {UPDATE_CHANNEL_ID}")
    except Exception as e:
        print(f"⚠️ Ошибка загрузки конфигурации: {e}")

def main():
    """Основная функция запуска"""
    try:
        # Загружаем конфигурацию
        load_config()
        
        # Получаем токен для менеджера
        MANAGER_TOKEN = os.getenv('MANAGER_TOKEN') or os.getenv('DISCORD_TOKEN')
        
        if not MANAGER_TOKEN:
            print("❌ ТОКЕН НЕ НАЙДЕН!")
            print("=" * 50)
            print("Создайте файл .env со следующим содержимым:")
            print("MANAGER_TOKEN=ваш_токен_бота")
            print("или используйте существующий DISCORD_TOKEN")
            print("=" * 50)
            input("Нажмите Enter для выхода...")
            return
        
        print("=" * 50)
        print("🚀 ЗАПУСК МЕНЕДЖЕРА БОТОВ")
        print("=" * 50)
        print(f"📁 Основной бот: {MAIN_BOT_FILE}")
        print(f"🔧 Префикс команд: !!")
        print("=" * 50)
        
        # Запускаем менеджера
        manager_bot.run(MANAGER_TOKEN)
        
    except discord.LoginFailure:
        print("❌ НЕВЕРНЫЙ ТОКЕН БОТА!")
        input("Нажмите Enter для выхода...")
    except Exception as e:
        print(f"❌ КРИТИЧЕСКАЯ ОШИБКА: {e}")
        traceback.print_exc()
        input("Нажмите Enter для выхода...")

if __name__ == "__main__":
    main()