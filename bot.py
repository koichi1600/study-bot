import discord
import os
import json
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.voice_states = True
intents.guilds = True
intents.messages = True
intents.message_content = True

client = discord.Client(intents=intents)

TARGET_VC_NAME = "自習室VC"
LOG_CHANNEL_NAME = "自習室"
DATA_FILE = "study_data.json"
MIN_STUDY_MINUTES = 10  # 10分未満は記録しない

active_sessions = {}


def load_data():
    if not os.path.exists(DATA_FILE):
        return {}

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError:
        return {}


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def add_study_time(user_name, minutes):
    data = load_data()
    today = datetime.now().strftime("%Y-%m-%d")

    if today not in data:
        data[today] = {}

    if user_name not in data[today]:
        data[today][user_name] = 0

    data[today][user_name] += minutes
    save_data(data)


def get_today_data():
    data = load_data()
    today = datetime.now().strftime("%Y-%m-%d")
    return data.get(today, {})


def format_minutes(minutes):
    hours = minutes // 60
    mins = minutes % 60

    if hours > 0:
        return f"{hours}時間{mins}分"
    return f"{mins}分"


@client.event
async def on_ready():
    print(f"ログイン完了: {client.user}")


@client.event
async def on_voice_state_update(member, before, after):
    if member.bot:
        return

    log_channel = discord.utils.get(member.guild.text_channels, name=LOG_CHANNEL_NAME)
    if log_channel is None:
        print(f"テキストチャンネル '{LOG_CHANNEL_NAME}' が見つかりません")
        return

    # 自習室VCに入ったときだけ開始
    entered_target_vc = (
        after.channel is not None
        and after.channel.name == TARGET_VC_NAME
        and (before.channel is None or before.channel.name != TARGET_VC_NAME)
    )

    if entered_target_vc:
        active_sessions[member.id] = {
            "name": member.display_name,
            "start": datetime.now()
        }
        return

    # 自習室VCから出た、または別VCに移動したときに終了判定
    left_target_vc = (
        member.id in active_sessions
        and before.channel is not None
        and before.channel.name == TARGET_VC_NAME
        and (
            after.channel is None
            or after.channel.name != TARGET_VC_NAME
        )
    )

    if left_target_vc:
        session = active_sessions.pop(member.id)
        duration = datetime.now() - session["start"]
        minutes = int(duration.total_seconds() // 60)

        # 10分未満は記録しない
        if minutes < MIN_STUDY_MINUTES:
            return

        add_study_time(session["name"], minutes)

        # 終了メッセージ
        await log_channel.send(
            f"{member.display_name} が勉強終了📚\n"
            f"今回の時間: {format_minutes(minutes)}"
        )

        # 今日の合計
        today_data = get_today_data()
        total_lines = ["📅 今日の勉強時間"]
        for name, total_minutes in today_data.items():
            total_lines.append(f"- {name}: {format_minutes(total_minutes)}")

        await log_channel.send("\n".join(total_lines))

        # 今日のランキング
        sorted_data = sorted(today_data.items(), key=lambda x: x[1], reverse=True)
        rank_lines = ["🏆 今日のランキング"]
        for i, (name, total_minutes) in enumerate(sorted_data, start=1):
            rank_lines.append(f"{i}位 {name}: {format_minutes(total_minutes)}")

        await log_channel.send("\n".join(rank_lines))


client.run(TOKEN)