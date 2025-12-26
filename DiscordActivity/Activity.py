import discord
from discord.ext import commands
from discord.ui import View, Button
import os
import sys
import traceback
from datetime import datetime
from dotenv import load_dotenv

# Загружаем переменные из .env файла
load_dotenv()

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

# Отключаем стандартную команду help
bot = commands.Bot(
    command_prefix='!', 
    intents=intents,
    help_command=None  # Отключаем стандартную команду help
)

# Словарь для хранения активностей
activities = {}

class ActivityView(View):
    def __init__(self, activity_id, creator_id):
        super().__init__(timeout=None)
        self.activity_id = activity_id
        self.creator_id = creator_id
        
    @discord.ui.button(label="Участвовать", style=discord.ButtonStyle.success, emoji="✅")
    async def participate_button(self, interaction: discord.Interaction, button: Button):
        try:
            if self.activity_id in activities:
                user = interaction.user
                activity = activities[self.activity_id]
                
                if user.id not in activity['participants']:
                    activity['participants'].append(user.id)
                    await interaction.response.send_message(f"{user.mention} добавлен(а) в список участников!", ephemeral=True)
                    
                    # Обновляем сообщение активности
                    await self.update_activity_message(interaction.channel)
                else:
                    await interaction.response.send_message("Вы уже в списке участников!", ephemeral=True)
            else:
                await interaction.response.send_message("Активность не найдена!", ephemeral=True)
        except Exception as e:
            print(f"Ошибка в participate_button: {e}")
            await interaction.response.send_message("Произошла ошибка!", ephemeral=True)
    
    @discord.ui.button(label="Отказаться", style=discord.ButtonStyle.danger, emoji="❌")
    async def decline_button(self, interaction: discord.Interaction, button: Button):
        try:
            if self.activity_id in activities:
                user = interaction.user
                activity = activities[self.activity_id]
                
                if user.id in activity['participants']:
                    activity['participants'].remove(user.id)
                    await interaction.response.send_message(f"{user.mention} удален(а) из списка участников!", ephemeral=True)
                    
                    # Обновляем сообщение активности
                    await self.update_activity_message(interaction.channel)
                else:
                    await interaction.response.send_message("Вас нет в списке участников!", ephemeral=True)
            else:
                await interaction.response.send_message("Активность не найдена!", ephemeral=True)
        except Exception as e:
            print(f"Ошибка в decline_button: {e}")
            await interaction.response.send_message("Произошла ошибка!", ephemeral=True)
    
    async def update_activity_message(self, channel):
        """Обновляет сообщение активности"""
        try:
            activity = activities[self.activity_id]
            message_id = activity['message_id']
            
            message = await channel.fetch_message(message_id)
            embed = self.create_activity_embed(activity)
            await message.edit(embed=embed, view=self)
        except Exception as e:
            print(f"Ошибка обновления сообщения: {e}")
    
    def create_activity_embed(self, activity):
        """Создает embed для активности"""
        creator = bot.get_user(activity['creator_id'])
        creator_name = creator.name if creator else "Неизвестно"
        
        embed = discord.Embed(
            title=f"🎯 {activity['title']}",
            description=activity['description'],
            color=discord.Color.blue(),
            timestamp=activity['created_at']
        )
        
        if creator and creator.avatar:
            embed.set_author(name=f"Создатель: {creator_name}", icon_url=creator.avatar.url)
        else:
            embed.set_author(name=f"Создатель: {creator_name}")
        
        # Добавляем поле с участниками
        participants_list = ""
        if activity['participants']:
            for user_id in activity['participants']:
                user = bot.get_user(user_id)
                if user:
                    participants_list += f"👤 {user.mention}\n"
        else:
            participants_list = "Пока нет участников"
        
        embed.add_field(
            name=f"📋 Участники ({len(activity['participants'])})",
            value=participants_list,
            inline=False
        )
        
        embed.set_footer(text=f"ID активности: {self.activity_id}")
        return embed

@bot.event
async def on_ready():
    print('=' * 50)
    print(f'✅ Бот {bot.user} успешно запущен!')
    print(f'🆔 ID бота: {bot.user.id}')
    print(f'📊 Количество серверов: {len(bot.guilds)}')
    print('=' * 50)
    
    # Устанавливаем статус бота
    try:
        await bot.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="активности | !помощь"
            )
        )
        print("📡 Статус бота установлен")
    except Exception as e:
        print(f"⚠️ Ошибка установки статуса: {e}")

@bot.event
async def on_command_error(ctx, error):
    """Обработчик ошибок команд"""
    if isinstance(error, commands.CommandNotFound):
        await ctx.send(f"❌ Команда не найдена. Используйте `!помощь` для списка команд")
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"❌ Не хватает аргументов. Используйте `!помощь` для справки")
    else:
        print(f"Ошибка в команде {ctx.command}: {error}")
        await ctx.send(f"❌ Произошла ошибка при выполнении команды")

@bot.command(name='создать', aliases=['create'])
async def create_activity(ctx, *, args):
    """
    Создает новую активность
    Использование: !создать Название | Описание
    """
    try:
        # Проверяем формат
        if '|' not in args:
            await ctx.send("❌ **Используйте правильный формат:**\n`!создать Название | Описание`\n\n**Пример:**\n`!создать Игра в мафию | Собираемся в 20:00`")
            return
            
        title, description = args.split('|', 1)
        title = title.strip()
        description = description.strip()
        
        # Проверяем длину
        if len(title) > 100:
            await ctx.send("❌ Название слишком длинное (максимум 100 символов)")
            return
            
        if len(description) > 1000:
            await ctx.send("❌ Описание слишком длинное (максимум 1000 символов)")
            return
        
        # Генерируем ID активности
        activity_id = str(len(activities) + 1)
        
        # Создаем активность
        activity = {
            'title': title,
            'description': description,
            'creator_id': ctx.author.id,
            'participants': [ctx.author.id],
            'created_at': datetime.now(),
            'message_id': None,
            'channel_id': ctx.channel.id
        }
        
        # Создаем view с кнопками
        view = ActivityView(activity_id, ctx.author.id)
        
        # Создаем embed
        creator = ctx.author
        embed = discord.Embed(
            title=f"🎯 {title}",
            description=description,
            color=discord.Color.green(),
            timestamp=activity['created_at']
        )
        
        if creator.avatar:
            embed.set_author(name=f"Создатель: {creator.name}", icon_url=creator.avatar.url)
        else:
            embed.set_author(name=f"Создатель: {creator.name}")
        
        embed.add_field(
            name=f"📋 Участники (1)",
            value=f"👤 {creator.mention}",
            inline=False
        )
        
        embed.set_footer(text=f"ID активности: {activity_id}")
        
        # Отправляем сообщение
        message = await ctx.send(embed=embed, view=view)
        
        # Сохраняем ID сообщения
        activity['message_id'] = message.id
        activities[activity_id] = activity
        
        # Отправляем подтверждение
        await ctx.send(f"✅ Активность **{title}** создана! ID: `{activity_id}`", delete_after=10)
        
    except Exception as e:
        print(f"Ошибка при создании активности: {e}")
        await ctx.send(f"❌ Ошибка при создании активности: {str(e)[:100]}")

@bot.command(name='список', aliases=['list'])
async def list_activities(ctx):
    """Показывает список всех активностей"""
    try:
        if not activities:
            await ctx.send("📭 Активностей пока нет!\nСоздайте первую с помощью `!создать`")
            return
        
        embed = discord.Embed(
            title="📋 Список активностей",
            description=f"Всего активностей: {len(activities)}",
            color=discord.Color.gold()
        )
        
        for activity_id, activity in activities.items():
            creator = bot.get_user(activity['creator_id'])
            creator_name = creator.name if creator else "Неизвестно"
            
            participants_count = len(activity['participants'])
            
            embed.add_field(
                name=f"#{activity_id} | {activity['title'][:50]}",
                value=f"👤 **Создатель:** {creator_name}\n"
                      f"👥 **Участников:** {participants_count}\n"
                      f"🔗 [Перейти](https://discord.com/channels/{ctx.guild.id}/{activity['channel_id']}/{activity['message_id']})",
                inline=False
            )
        
        await ctx.send(embed=embed)
    except Exception as e:
        print(f"Ошибка при выводе списка: {e}")
        await ctx.send("❌ Ошибка при выводе списка активностей")

@bot.command(name='удалить', aliases=['delete'])
async def delete_activity(ctx, activity_id: str = None):
    """Удаляет активность (только создатель или администратор)"""
    try:
        if activity_id is None:
            await ctx.send("❌ Укажите ID активности: `!удалить [ID]`")
            return
            
        if activity_id in activities:
            activity = activities[activity_id]
            
            # Проверяем права
            if ctx.author.id == activity['creator_id'] or ctx.author.guild_permissions.administrator:
                try:
                    # Пытаемся удалить сообщение активности
                    channel = bot.get_channel(activity['channel_id'])
                    if channel:
                        message = await channel.fetch_message(activity['message_id'])
                        await message.delete()
                except:
                    pass
                
                # Удаляем активность из словаря
                del activities[activity_id]
                await ctx.send(f"✅ Активность **{activity_id}** удалена!")
            else:
                await ctx.send("❌ У вас нет прав для удаления этой активности!")
        else:
            await ctx.send(f"❌ Активность с ID **{activity_id}** не найдена!")
    except Exception as e:
        print(f"Ошибка при удалении активности: {e}")
        await ctx.send("❌ Ошибка при удалении активности")

@bot.command(name='очистить', aliases=['clear'])
@commands.has_permissions(administrator=True)
async def clear_activities(ctx):
    """Очищает все активности (только для администраторов)"""
    try:
        global activities
        count = len(activities)
        
        if count > 0:
            activities = {}
            await ctx.send(f"✅ Удалено **{count}** активностей!")
        else:
            await ctx.send("📭 Активностей для удаления нет!")
    except Exception as e:
        print(f"Ошибка при очистке активностей: {e}")
        await ctx.send("❌ Ошибка при очистке активностей")

@bot.command(name='помощь', aliases=['help'])
async def help_command(ctx):
    """Показывает помощь по командам"""
    embed = discord.Embed(
        title="📖 Помощь по командам бота активностей",
        description="Бот для создания активностей с системой участия через кнопки",
        color=discord.Color.purple()
    )
    
    commands_list = [
        ("`!создать Название | Описание`", "Создать активность\n*(пример: `!создать Игра | Собираемся в 20:00`)*"),
        ("`!список`", "Показать все активности"),
        ("`!удалить [ID]`", "Удалить активность"),
        ("`!очистить`", "Очистить ВСЕ активности (только для админов)"),
        ("`!помощь`", "Эта справка"),
        ("`!пинг`", "Проверка работы бота"),
        ("`!инфо`", "Информация о боте")
    ]
    
    for cmd, desc in commands_list:
        embed.add_field(name=cmd, value=desc, inline=False)
    
    embed.add_field(
        name="ℹ️ Как это работает?",
        value="1. Создаете активность командой `!создать`\n2. Появятся кнопки ✅ Участвовать и ❌ Отказаться\n3. Участники нажимают кнопки для участия\n4. Список участников обновляется автоматически",
        inline=False
    )
    
    embed.set_footer(text="📝 Активности сохраняются только пока бот запущен")
    await ctx.send(embed=embed)

@bot.command(name='пинг', aliases=['ping'])
async def ping_command(ctx):
    """Проверка работы бота"""
    latency = round(bot.latency * 1000)
    embed = discord.Embed(
        title="🏓 Понг!",
        color=discord.Color.green()
    )
    embed.add_field(name="Задержка", value=f"{latency}мс", inline=True)
    embed.add_field(name="Активностей", value=f"{len(activities)}", inline=True)
    await ctx.send(embed=embed)

@bot.command(name='инфо', aliases=['info'])
async def bot_info(ctx):
    """Информация о боте"""
    embed = discord.Embed(
        title="🤖 Информация о боте",
        description="Бот для управления активностями Discord",
        color=discord.Color.blue()
    )
    
    embed.add_field(name="👑 Разработчик", value="Melnikov AK. Stenford", inline=True)
    embed.add_field(name="⚙️ Версия", value="0.2", inline=True)
    embed.add_field(name="🏓 Задержка", value=f"{round(bot.latency * 1000)}мс", inline=True)
    embed.add_field(name="📊 Активностей", value=f"{len(activities)}", inline=True)
    embed.add_field(name="🌐 Серверов", value=f"{len(bot.guilds)}", inline=True)
    embed.add_field(name="💡 Префикс", value="!", inline=True)
    
    await ctx.send(embed=embed)

# Простая команда для тестирования
@bot.command(name='тест', aliases=['test'])
async def test_command(ctx):
    """Тестовая команда для проверки работы бота"""
    await ctx.send("✅ Бот работает нормально! Используйте `!помощь` для списка команд")

# Обработка ошибок запуска
def main():
    try:
        TOKEN = os.getenv('DISCORD_TOKEN')
        
        if not TOKEN:
            print("❌ ТОКЕН НЕ НАЙДЕН!")
            print("=" * 50)
            print("ИНСТРУКЦИЯ ПО НАСТРОЙКЕ:")
            print("1. Создайте файл .env в папке с ботом")
            print("2. Добавьте в него строку:")
            print("   DISCORD_TOKEN=ваш_токен_бота")
            print("3. Сохраните файл и перезапустите бота")
            print("=" * 50)
            
            # Создаем пример файла .env
            try:
                with open('.env.example', 'w', encoding='utf-8') as f:
                    f.write('DISCORD_TOKEN=ваш_токен_бота_здесь\n')
                print("✅ Создан пример файла .env.example")
            except:
                pass
            
            input("Нажмите Enter для выхода...")
            return
        
        print("=" * 50)
        print("🚀 ЗАПУСК ДИСКОРД БОТА")
        print("=" * 50)
        print(f"📁 Текущая папка: {os.getcwd()}")
        print(f"📄 Файл бота: {os.path.basename(__file__)}")
        print("=" * 50)
        
        # Проверяем наличие библиотек
        try:
            import discord
            print("✅ Библиотека discord.py найдена")
        except ImportError as e:
            print("❌ discord.py не установлена!")
            print("Установите командой: pip install discord.py")
            input("Нажмите Enter для выхода...")
            return
        
        bot.run(TOKEN)
        
    except discord.LoginFailure:
        print("❌ НЕВЕРНЫЙ ТОКЕН БОТА!")
        print("Проверьте токен в файле .env")
        input("Нажмите Enter для выхода...")
    except Exception as e:
        print(f"❌ КРИТИЧЕСКАЯ ОШИБКА: {e}")
        print(traceback.format_exc())
        input("Нажмите Enter для выхода...")

if __name__ == "__main__":
    main()