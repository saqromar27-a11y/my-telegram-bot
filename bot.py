from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
import html
import json
import os
import random
import string
import threading
import time
import telebot
from telebot import types

BOT_TOKEN = os.environ.get("BOT_TOKEN", "9262966665:AAHbFP00rSTC82VnJC02W17XSe7R-qQaFHw")
OWNER_ID = 5565386577
CHANNEL_URL = "https://t.me/XSAQR_3"
CHANNEL_USERNAME = "@XSAQR_3"
DATA_FILE = "sarahni_data.json"

bot = telebot.TeleBot(BOT_TOKEN)


class HealthHandler(BaseHTTPRequestHandler):

  def do_GET(self):
    self.send_response(200)
    self.end_headers()
    self.wfile.write(b"OK")

  def log_message(self, format, *args):
    pass


def run_web_server():
  port = int(os.environ.get("PORT", 10000))
  server = HTTPServer(("0.0.0.0", port), HealthHandler)
  server.serve_forever()


threading.Thread(target=run_web_server, daemon=True).start()


def load_data():
  default_data = {
      "code_to_user": {},
      "user_to_code": {},
      "blocked_by_owner": [],
      "user_blocks": {},
      "reply_target_by_msg": {},
      "active_sessions": {},
      "seen_users": [],
      "total_confessions": 0,
      "total_replies": 0,
  }
  if os.path.exists(DATA_FILE):
    try:
      with open(DATA_FILE, "r", encoding="utf-8") as f:
        loaded = json.load(f)
        for k, v in default_data.items():
          if k not in loaded:
            loaded[k] = v
        return loaded
    except Exception:
      pass
  return default_data


def save_data():
  try:
    with open(DATA_FILE, "w", encoding="utf-8") as f:
      json.dump(data, f, ensure_ascii=False, indent=2)
  except Exception:
    pass


data = load_data()


def is_subscribed(user_id):
  try:
    member = bot.get_chat_member(CHANNEL_USERNAME, int(user_id))
    return member.status in ("creator", "administrator", "member", "restricted")
  except Exception:
    return False


def build_force_sub_markup(pending_target_id=None):
  markup = types.InlineKeyboardMarkup()
  markup.add(types.InlineKeyboardButton("📢 اشترك في القناة أولاً", url=CHANNEL_URL))
  cb = f"chksub:{pending_target_id}" if pending_target_id else "chksub:0"
  markup.add(types.InlineKeyboardButton("✅ تحقق من الاشتراك", callback_data=cb))
  return markup


def send_force_sub_prompt(chat_id, pending_target_id=None):
  bot.send_message(
      chat_id,
      "⚠️ <b>عذراً، لا يمكنك استخدام البوت قبل الاشتراك في القناة:</b>\n"
      "━━━━━━━━━━━━━━━\n"
      f"📌 اشترك في القناة ثم اضغط على زر <b>تحقق من الاشتراك</b> للمتابعة.\n{CHANNEL_URL}",
      parse_mode="HTML",
      reply_markup=build_force_sub_markup(pending_target_id),
  )


def set_active_target(sender_id, target_id):
  data["active_sessions"][str(sender_id)] = int(target_id)
  save_data()


def get_active_target(sender_id):
  val = data.get("active_sessions", {}).get(str(sender_id))
  return int(val) if val is not None else None


def clear_active_target(sender_id):
  if str(sender_id) in data.get("active_sessions", {}):
    del data["active_sessions"][str(sender_id)]
    save_data()


def is_user_blocked_by(sender_id, receiver_id):
  sender_id = int(sender_id)
  receiver_id = int(receiver_id)
  if receiver_id == OWNER_ID and sender_id in data.get("blocked_by_owner", []):
    return True
  receiver_blocked_list = data.get("user_blocks", {}).get(str(receiver_id), [])
  return sender_id in receiver_blocked_list


def block_user_for_receiver(receiver_id, sender_id):
  receiver_id = int(receiver_id)
  sender_id = int(sender_id)
  if receiver_id == OWNER_ID:
    if sender_id not in data["blocked_by_owner"]:
      data["blocked_by_owner"].append(sender_id)
  key = str(receiver_id)
  if key not in data["user_blocks"]:
    data["user_blocks"][key] = []
  if sender_id not in data["user_blocks"][key]:
    data["user_blocks"][key].append(sender_id)
  save_data()


def unblock_user_for_receiver(receiver_id, sender_id):
  receiver_id = int(receiver_id)
  sender_id = int(sender_id)
  removed = False
  if receiver_id == OWNER_ID and sender_id in data["blocked_by_owner"]:
    data["blocked_by_owner"].remove(sender_id)
    removed = True
  key = str(receiver_id)
  if key in data["user_blocks"] and sender_id in data["user_blocks"][key]:
    data["user_blocks"][key].remove(sender_id)
    removed = True
  if removed:
    save_data()
  return removed


def generate_custom_code():
  letters = string.ascii_uppercase
  digits = string.digits
  while True:
    part1 = "".join(random.choices(letters, k=2))
    digit = random.choice(digits)
    part2 = "".join(random.choices(letters, k=3))
    code = f"{part1}{digit}{part2}"
    if code not in data["code_to_user"]:
      return code


def get_or_create_code(user_id):
  uid_str = str(user_id)
  if uid_str in data["user_to_code"]:
    return data["user_to_code"][uid_str]
  code = generate_custom_code()
  data["code_to_user"][code] = int(user_id)
  data["user_to_code"][uid_str] = code
  save_data()
  return code


def now_formatted():
  return datetime.now().strftime("%Y/%m/%d - %H:%M:%S")


def format_user_name(chat_obj):
  if not chat_obj:
    return "مستخدم"
  full_name = (
      f"{getattr(chat_obj, 'first_name', '') or ''} "
      f"{getattr(chat_obj, 'last_name', '') or ''}"
  ).strip()
  if full_name:
    return full_name
  if getattr(chat_obj, "username", None):
    return f"@{chat_obj.username}"
  return "مستخدم"


def build_profile_link_html(user_id, display_name):
  safe_name = html.escape(display_name or "مستخدم")
  return f'<a href="tg://user?id={user_id}">{safe_name}</a>'


def build_inline_markup(extra_buttons=None):
  markup = types.InlineKeyboardMarkup()
  if extra_buttons:
    for row in extra_buttons:
      if isinstance(row, list):
        markup.row(*row)
      else:
        markup.add(row)
  markup.add(types.InlineKeyboardButton("قناة المطور", url=CHANNEL_URL))
  return markup


def build_channel_markup():
  return build_inline_markup()


def build_block_markup(sender_code, is_blocked=False):
  if is_blocked:
    btn = types.InlineKeyboardButton(
        f"✅ إلغاء حظر ({sender_code})",
        callback_data=f"unblk:{sender_code}",
    )
  else:
    btn = types.InlineKeyboardButton(
        "🚫 حظر المرسل",
        callback_data=f"blk:{sender_code}",
    )
  return build_inline_markup(extra_buttons=[btn])


def send_bot_msg(chat_id, text, reply_markup=None, parse_mode=None, reply_to_message_id=None):
  if reply_markup is None:
    reply_markup = build_channel_markup()
  return bot.send_message(
      chat_id,
      text,
      reply_markup=reply_markup,
      parse_mode=parse_mode,
      reply_to_message_id=reply_to_message_id,
  )


def build_owner_commands_text():
  return (
      "🛠️ <b>قائمة أوامر المالك (خاصة بك فقط):</b>\n"
      "━━━━━━━━━━━━━━━\n"
      "• <code>/stats</code> — عرض إحصائيات البوت (المستخدمين، الأكواد،"
      " المحظورين، المصارحات، الردود، الجلسات).\n"
      "• <code>/info الكود</code> — كشف الاسم (مع رابط مباشر للحساب)، اليوزر،"
      " والـ ID لصاحب الكود (مثال: <code>/info SQ7KLM</code>).\n"
      "• <code>/send الكود الرسالة</code> — إرسال رسالة مباشرة لكود معين من"
      " طرفك وفتح جلسة معه (مثال: <code>/send SQ7KLM هلا</code>).\n"
      "• <code>/broadcast الرسالة</code> — إرسال رسالة جماعية لكل المستخدمين"
      " المسجلين.\n"
      "• <code>/حظر</code> أو <code>/block</code> — بالرد (Reply) على رسالة لحظر"
      " صاحبها من مراسلتك.\n"
      "• <code>/unblock الكود</code> — فك الحظر عن كود محظور (مثال:"
      " <code>/unblock SQ7KLM</code>).\n"
      "• <code>/help</code> أو <code>/commands</code> — إظهار هذه القائمة في أي"
      " وقت."
  )


def save_reply_link(msg_id, sender_id, sender_code):
  data["reply_target_by_msg"][str(msg_id)] = [int(sender_id), sender_code]
  save_data()


def get_reply_link(msg_id):
  val = data["reply_target_by_msg"].get(str(msg_id))
  if not val:
    return None
  return int(val[0]), val[1]


def notify_owner_if_new_user(user):
  if not user:
    return
  is_new = user.id not in data["seen_users"]
  if is_new:
    data["seen_users"].append(user.id)
    save_data()
  if not is_new or user.id == OWNER_ID:
    return

  name = format_user_name(user)
  profile_link = build_profile_link_html(user.id, name)
  username = f"@{user.username}" if user.username else "لا يوجد"
  time_str = now_formatted()

  try:
    send_bot_msg(
        OWNER_ID,
        f"🆕 <b>مستخدم جديد بدأ استخدام البوت:</b>\n"
        f"━━━━━━━━━━━━━━━\n"
        f"• الاسم: {profile_link}\n"
        f"• اليوزر: {html.escape(username)}\n"
        f"• المعرف (ID): <code>{user.id}</code>\n"
        f"• الوقت: {time_str}",
        parse_mode="HTML",
    )
  except Exception:
    pass


def build_user_home_text(bot_username, user_id):
  my_link = f"https://t.me/{bot_username}?start={user_id}"
  return (
      "⚡ بوت صارحني\n\n"
      "▫️ استقبل النقد والآراء والمصارحات بسرية تامة من أصدقائك واللي"
      " حولك.\n"
      "▫️ احصل على رابطك الخاص وشاركه مع الناس.\n"
      "▫️ اقرأ المصارحات وردّ عليها بكل خصوصية.\n"
      "━━━━━━━━━━━━━━━\n"
      f"🔗 رابطك الخاص:\n{my_link}"
  )


def build_target_prompt_text(target_name):
  return (
      "⚡ أهلاً بك ..\n"
      f"▫️ سيتم إرسال رسائلك إلى ({target_name}) بسرية تامة دون كشف هويتك.\n"
      "▫️ اكتب أو أرسل ما تشاء (نص، صورة، صوت، فيديو، ملصق) وستبقى الجلسة"
      " مفتوحة لإرسال أكثر من رسالة.\n"
      "▫️ لإغلاق الجلسة والحصول على رابطك الخاص أرسل /start.\n"
      "━━━━━━━━━━━━━━━\n"
      "💌 شارك صراحتك بكل أريحية."
  )


def forward_media_or_text(message, target_id, sender_code):
  time_str = now_formatted()
  header = (
      f"📩 وصلتك مصارحة جديدة\n"
      f"━━━━━━━━━━━━━━━\n"
      f"⏱ الوقت: {time_str}\n"
      f"🏷️ الكود: #{sender_code}\n"
  )
  footer = "\n━━━━━━━━━━━━━━━\n💡 اعمل رد (Reply) على هذه الرسالة لإرسال ردك."
  markup = build_block_markup(sender_code, is_blocked=False)

  if message.content_type == "text":
    sent = bot.send_message(
        target_id, f"{header}\n{message.text}{footer}", reply_markup=markup
    )
  elif message.content_type == "photo":
    caption = (
        f"{header}\n{message.caption}{footer}"
        if message.caption
        else f"{header}{footer}"
    )
    sent = bot.send_photo(
        target_id,
        message.photo[-1].file_id,
        caption=caption,
        reply_markup=markup,
    )
  elif message.content_type == "voice":
    sent = bot.send_voice(
        target_id,
        message.voice.file_id,
        caption=f"{header}{footer}",
        reply_markup=markup,
    )
  elif message.content_type == "video":
    caption = (
        f"{header}\n{message.caption}{footer}"
        if message.caption
        else f"{header}{footer}"
    )
    sent = bot.send_video(
        target_id,
        message.video.file_id,
        caption=caption,
        reply_markup=markup,
    )
  elif message.content_type == "audio":
    caption = (
        f"{header}\n{message.caption}{footer}"
        if message.caption
        else f"{header}{footer}"
    )
    sent = bot.send_audio(
        target_id,
        message.audio.file_id,
        caption=caption,
        reply_markup=markup,
    )
  elif message.content_type == "document":
    caption = (
        f"{header}\n{message.caption}{footer}"
        if message.caption
        else f"{header}{footer}"
    )
    sent = bot.send_document(
        target_id,
        message.document.file_id,
        caption=caption,
        reply_markup=markup,
    )
  elif message.content_type == "video_note":
    sent = bot.send_video_note(
        target_id,
        message.video_note.file_id,
        reply_markup=build_channel_markup(),
    )
    follow = bot.send_message(
        target_id, f"{header}{footer}", reply_markup=markup
    )
    save_reply_link(follow.message_id, message.from_user.id, sender_code)
    return sent
  elif message.content_type == "sticker":
    sent = bot.send_sticker(
        target_id,
        message.sticker.file_id,
        reply_markup=build_channel_markup(),
    )
    follow = bot.send_message(
        target_id, f"{header}{footer}", reply_markup=markup
    )
    save_reply_link(follow.message_id, message.from_user.id, sender_code)
    return sent
  else:
    send_bot_msg(message.chat.id, "هذا النوع من الرسائل غير مدعوم حالياً.")
    return None

  save_reply_link(sent.message_id, message.from_user.id, sender_code)
  return sent


def deliver_confession_to_target(message, target_id):
  if is_user_blocked_by(message.from_user.id, target_id):
    send_bot_msg(message.chat.id, "عذراً، لا يمكن إرسال الرسالة.")
    return

  sender_code = get_or_create_code(message.from_user.id)
  try:
    sent = forward_media_or_text(message, target_id, sender_code)
    if sent:
      data["total_confessions"] += 1
      save_data()
      send_bot_msg(
          message.chat.id,
          "✅ تم إرسال رسالتك بشكل مجهول.\n"
          "💬 الجلسة ما زالت مفتوحة، يمكنك إرسال رسالة أخرى مباشرة أو إرسال /start للعودة.",
      )
  except Exception:
    send_bot_msg(
        message.chat.id,
        "تعذر إرسال الرسالة، تأكد أن صاحب الرابط قد بدأ المحادثة مع البوت.",
    )


def open_target_session(chat_id, sender_id, target_id):
  if target_id == sender_id:
    clear_active_target(sender_id)
    send_bot_msg(
        chat_id,
        "هاذ رابطك يا حلو 🙄 شاركه مع غيرك.",
    )
    return

  set_active_target(sender_id, target_id)
  try:
    target_chat = bot.get_chat(target_id)
    target_name = format_user_name(target_chat)
  except Exception:
    target_name = "مستخدم"

  send_bot_msg(
      chat_id,
      build_target_prompt_text(target_name),
      reply_markup=build_channel_markup(),
  )


def show_home_screen(chat_id, user_id):
  clear_active_target(user_id)
  me = bot.get_me()
  send_bot_msg(
      chat_id,
      build_user_home_text(me.username, user_id),
      reply_markup=build_channel_markup(),
  )
  if user_id == OWNER_ID:
    send_bot_msg(
        chat_id, build_owner_commands_text(), parse_mode="HTML"
    )


@bot.callback_query_handler(func=lambda call: call.data and call.data.startswith("chksub:"))
def handle_check_sub_callback(call):
  user_id = call.from_user.id
  if not is_subscribed(user_id):
    bot.answer_callback_query(
        call.id, "⚠️ لم يتم العثور على اشتراكك في القناة بعد، اشترك أولاً.", show_alert=True
    )
    return

  bot.answer_callback_query(call.id, "✅ تم التحقق من اشتراكك بنجاح!")
  try:
    bot.delete_message(call.message.chat.id, call.message.message_id)
  except Exception:
    pass

  notify_owner_if_new_user(call.from_user)
  pending_str = call.data.split(":", 1)[1]
  if pending_str.isdigit() and int(pending_str) != 0:
    open_target_session(call.message.chat.id, user_id, int(pending_str))
  else:
    show_home_screen(call.message.chat.id, user_id)


@bot.callback_query_handler(
    func=lambda call: call.data and call.data.startswith(("blk:", "unblk:"))
)
def handle_block_callback(call):
  if not is_subscribed(call.from_user.id):
    bot.answer_callback_query(
        call.id, "⚠️ يجب الاشتراك في القناة أولاً لاستخدام البوت.", show_alert=True
    )
    send_force_sub_prompt(call.message.chat.id)
    return

  action, sender_code = call.data.split(":", 1)
  sender_code = sender_code.strip().upper()
  receiver_id = call.from_user.id
  sender_id = data["code_to_user"].get(sender_code)

  if not sender_id:
    bot.answer_callback_query(
        call.id, "⚠️ لم يتم العثور على بيانات هذا المرسل.", show_alert=True
    )
    return

  if sender_id == receiver_id:
    bot.answer_callback_query(
        call.id, "لا يمكنك حظر نفسك.", show_alert=True
    )
    return

  if action == "blk":
    block_user_for_receiver(receiver_id, sender_id)
    try:
      bot.edit_message_reply_markup(
          chat_id=call.message.chat.id,
          message_id=call.message.message_id,
          reply_markup=build_block_markup(sender_code, is_blocked=True),
      )
    except Exception:
      pass
    bot.answer_callback_query(
        call.id, f"🚫 تم حظر المرسل ({sender_code}) عنك.", show_alert=True
    )
  elif action == "unblk":
    unblock_user_for_receiver(receiver_id, sender_id)
    try:
      bot.edit_message_reply_markup(
          chat_id=call.message.chat.id,
          message_id=call.message.message_id,
          reply_markup=build_block_markup(sender_code, is_blocked=False),
      )
    except Exception:
      pass
    bot.answer_callback_query(
        call.id, f"✅ تم إلغاء الحظر عن ({sender_code}).", show_alert=True
    )


@bot.message_handler(commands=["help", "commands"])
def handle_owner_help(message):
  if not is_subscribed(message.from_user.id):
    send_force_sub_prompt(message.chat.id)
    return
  if message.from_user.id != OWNER_ID:
    return
  send_bot_msg(
      message.chat.id, build_owner_commands_text(), parse_mode="HTML"
  )


@bot.message_handler(commands=["start"])
def handle_start(message):
  bot.clear_step_handler_by_chat_id(message.chat.id)
  parts = message.text.split(maxsplit=1)
  pending_target = int(parts[1].strip()) if (len(parts) > 1 and parts[1].strip().isdigit()) else None

  if not is_subscribed(message.from_user.id):
    send_force_sub_prompt(message.chat.id, pending_target)
    return

  notify_owner_if_new_user(message.from_user)

  if pending_target is not None:
    open_target_session(message.chat.id, message.from_user.id, pending_target)
    return

  show_home_screen(message.chat.id, message.from_user.id)


@bot.message_handler(commands=["stats"])
def handle_stats(message):
  if not is_subscribed(message.from_user.id):
    send_force_sub_prompt(message.chat.id)
    return
  if message.from_user.id != OWNER_ID:
    return
  total_users = len(data["seen_users"])
  total_codes = len(data["code_to_user"])
  total_blocked = len(data["blocked_by_owner"])
  total_confessions = data["total_confessions"]
  total_replies = data["total_replies"]
  active_sessions = len(data["active_sessions"])

  send_bot_msg(
      message.chat.id,
      f"📊 <b>إحصائيات البوت:</b>\n"
      f"━━━━━━━━━━━━━━━\n"
      f"👥 إجمالي المستخدمين: <b>{total_users}</b>\n"
      f"🏷️ الأكواد المسجلة: <b>{total_codes}</b>\n"
      f"🚫 المحظورون: <b>{total_blocked}</b>\n"
      f"📩 إجمالي المصارحات: <b>{total_confessions}</b>\n"
      f"💬 إجمالي الردود: <b>{total_replies}</b>\n"
      f"🔗 الجلسات النشطة حالياً: <b>{active_sessions}</b>",
      parse_mode="HTML",
  )


@bot.message_handler(commands=["send"])
def handle_owner_send(message):
  if not is_subscribed(message.from_user.id):
    send_force_sub_prompt(message.chat.id)
    return
  if message.from_user.id != OWNER_ID:
    return
  parts = message.text.split(maxsplit=2)
  if len(parts) < 3:
    send_bot_msg(
        message.chat.id,
        "الاستخدام الصحيح:\n<code>/send SQ7KLM نص الرسالة</code>",
        parse_mode="HTML",
    )
    return

  code = parts[1].strip().lstrip("#").upper()
  text_to_send = parts[2].strip()
  target_id = data["code_to_user"].get(code)
  if not target_id:
    send_bot_msg(message.chat.id, f"الكود ({code}) غير موجود.")
    return

  owner_code = get_or_create_code(OWNER_ID)
  time_str = now_formatted()
  msg_text = (
      f"📩 وصلتك رسالة جديدة\n"
      f"━━━━━━━━━━━━━━━\n"
      f"⏱ الوقت: {time_str}\n"
      f"🏷️ الكود: #{owner_code}\n\n"
      f"{text_to_send}"
      f"\n━━━━━━━━━━━━━━━\n💡 اعمل رد (Reply) على هذه الرسالة لإرسال ردك."
  )
  try:
    sent = bot.send_message(
        target_id,
        msg_text,
        reply_markup=build_block_markup(owner_code, is_blocked=False),
    )
    save_reply_link(sent.message_id, OWNER_ID, owner_code)
    set_active_target(OWNER_ID, target_id)
    send_bot_msg(
        message.chat.id,
        f"✅ تم إرسال رسالتك إلى ({code}) وتم فتح جلسة مستمرة معه.",
    )
  except Exception:
    send_bot_msg(message.chat.id, "تعذر إرسال الرسالة لهذا المستخدم.")


@bot.message_handler(commands=["broadcast"])
def handle_broadcast(message):
  if not is_subscribed(message.from_user.id):
    send_force_sub_prompt(message.chat.id)
    return
  if message.from_user.id != OWNER_ID:
    return
  parts = message.text.split(maxsplit=1)
  if len(parts) < 2 or not parts[1].strip():
    send_bot_msg(
        message.chat.id,
        "الاستخدام الصحيح:\n<code>/broadcast البوت عاد للعمل الآن</code>",
        parse_mode="HTML",
    )
    return

  broadcast_text = parts[1].strip()
  users = list(dict.fromkeys(data.get("seen_users", [])))
  if not users:
    send_bot_msg(message.chat.id, "لا يوجد مستخدمون مسجلون حالياً.")
    return

  status_msg = send_bot_msg(
      message.chat.id,
      f"⏳ جاري إرسال الرسالة إلى {len(users)} مستخدم...",
  )
  sent_count = 0
  failed_count = 0

  for uid in users:
    try:
      send_bot_msg(uid, broadcast_text)
      sent_count += 1
    except Exception:
      failed_count += 1
    time.sleep(0.06)

  bot.edit_message_text(
      f"✅ اكتمل الإرسال الجماعي:\n"
      f"• وصلت بنجاح: <b>{sent_count}</b>\n"
      f"• تعذر إرسالها: <b>{failed_count}</b>",
      chat_id=message.chat.id,
      message_id=status_msg.message_id,
      parse_mode="HTML",
      reply_markup=build_channel_markup(),
  )


@bot.message_handler(commands=["حظر", "block"])
def handle_ban_reply(message):
  if not is_subscribed(message.from_user.id):
    send_force_sub_prompt(message.chat.id)
    return
  if message.from_user.id != OWNER_ID:
    return
  if not message.reply_to_message:
    send_bot_msg(
        message.chat.id, "قم بالرد على الرسالة ثم اكتب /حظر"
    )
    return
  target_info = get_reply_link(message.reply_to_message.message_id)
  if not target_info:
    send_bot_msg(message.chat.id, "لم يتم العثور على بيانات هذه الرسالة.")
    return
  sender_id, sender_code = target_info
  block_user_for_receiver(OWNER_ID, sender_id)
  send_bot_msg(message.chat.id, f"تم حظر المرسل ({sender_code}).")


@bot.message_handler(commands=["unblock"])
def handle_unblock(message):
  if not is_subscribed(message.from_user.id):
    send_force_sub_prompt(message.chat.id)
    return
  if message.from_user.id != OWNER_ID:
    return
  parts = message.text.split(maxsplit=1)
  if len(parts) < 2:
    send_bot_msg(message.chat.id, "اكتب: /unblock الكود")
    return
  code = parts[1].strip().lstrip("#").upper()
  sender_id = data["code_to_user"].get(code)
  if sender_id and unblock_user_for_receiver(OWNER_ID, sender_id):
    send_bot_msg(message.chat.id, f"تم فك الحظر عن ({code}).")
  else:
    send_bot_msg(message.chat.id, "الكود غير موجود أو غير محظور.")


@bot.message_handler(commands=["info"])
def handle_info(message):
  if not is_subscribed(message.from_user.id):
    send_force_sub_prompt(message.chat.id)
    return
  if message.from_user.id != OWNER_ID:
    return
  parts = message.text.split(maxsplit=1)
  if len(parts) < 2:
    send_bot_msg(message.chat.id, "اكتب: /info الكود")
    return
  code = parts[1].strip().lstrip("#").upper()
  sender_id = data["code_to_user"].get(code)
  if not sender_id:
    send_bot_msg(message.chat.id, "الكود غير موجود.")
    return
  try:
    chat_info = bot.get_chat(sender_id)
    full_name = format_user_name(chat_info)
    profile_link = build_profile_link_html(sender_id, full_name)
    username = f"@{chat_info.username}" if chat_info.username else "لا يوجد"
    send_bot_msg(
        message.chat.id,
        f"• الاسم: {profile_link}\n"
        f"• اليوزر: {html.escape(username)}\n"
        f"• المعرف (ID): <code>{sender_id}</code>",
        parse_mode="HTML",
    )
  except Exception as e:
    send_bot_msg(message.chat.id, f"تعذر جلب المعلومات: {e}")


@bot.message_handler(
    content_types=[
        "text",
        "photo",
        "voice",
        "video",
        "audio",
        "document",
        "video_note",
        "sticker",
    ],
    func=lambda m: m.reply_to_message is not None,
)
def handle_reply_back(message):
  if not is_subscribed(message.from_user.id):
    send_force_sub_prompt(message.chat.id)
    return

  target_info = get_reply_link(message.reply_to_message.message_id)
  if not target_info:
    active_target = get_active_target(message.from_user.id)
    if active_target:
      deliver_confession_to_target(message, active_target)
      return
    send_bot_msg(
        message.chat.id,
        "⚠️ هذه الرسالة لا ترتبط بمحادثة نشطة. قم بالرد (Reply) على رسالة"
        " مصارحة أو رد حديث، أو افتح رابط الشخص لمراسلته.",
    )
    return

  original_sender_id, _ = target_info
  if is_user_blocked_by(message.from_user.id, original_sender_id):
    send_bot_msg(message.chat.id, "عذراً، لا يمكن إرسال الرد.")
    return

  set_active_target(message.from_user.id, original_sender_id)

  replier_code = get_or_create_code(message.from_user.id)
  time_str = now_formatted()
  reply_prefix = (
      f"💭 جاءك رد جديد\n"
      f"━━━━━━━━━━━━━━━\n"
      f"⏱ الوقت: {time_str}\n"
      f"🏷️ الكود: #{replier_code}\n\n"
  )
  reply_suffix = (
      "\n\n━━━━━━━━━━━━━━━\n💡 اعمل رد (Reply) على هذه الرسالة لإرسال ردك."
  )
  markup = build_block_markup(replier_code, is_blocked=False)

  try:
    if message.content_type == "text":
      sent = bot.send_message(
          original_sender_id,
          f"{reply_prefix}{message.text}{reply_suffix}",
          reply_markup=markup,
      )
    elif message.content_type == "photo":
      cap = (
          f"{reply_prefix}{message.caption}{reply_suffix}"
          if message.caption
          else f"{reply_prefix}{reply_suffix}"
      )
      sent = bot.send_photo(
          original_sender_id,
          message.photo[-1].file_id,
          caption=cap,
          reply_markup=markup,
      )
    elif message.content_type == "voice":
      sent = bot.send_voice(
          original_sender_id,
          message.voice.file_id,
          caption=f"{reply_prefix}{reply_suffix}",
          reply_markup=markup,
      )
    elif message.content_type == "video":
      cap = (
          f"{reply_prefix}{message.caption}{reply_suffix}"
          if message.caption
          else f"{reply_prefix}{reply_suffix}"
      )
      sent = bot.send_video(
          original_sender_id,
          message.video.file_id,
          caption=cap,
          reply_markup=markup,
      )
    elif message.content_type == "audio":
      cap = (
          f"{reply_prefix}{message.caption}{reply_suffix}"
          if message.caption
          else f"{reply_prefix}{reply_suffix}"
      )
      sent = bot.send_audio(
          original_sender_id,
          message.audio.file_id,
          caption=cap,
          reply_markup=markup,
      )
    elif message.content_type == "document":
      cap = (
          f"{reply_prefix}{message.caption}{reply_suffix}"
          if message.caption
          else f"{reply_prefix}{reply_suffix}"
      )
      sent = bot.send_document(
          original_sender_id,
          message.document.file_id,
          caption=cap,
          reply_markup=markup,
      )
    elif message.content_type == "video_note":
      sent = bot.send_video_note(
          original_sender_id,
          message.video_note.file_id,
          reply_markup=build_channel_markup(),
      )
      follow = bot.send_message(
          original_sender_id,
          f"{reply_prefix}{reply_suffix}",
          reply_markup=markup,
      )
      save_reply_link(follow.message_id, message.from_user.id, replier_code)
      data["total_replies"] += 1
      save_data()
      send_bot_msg(
          message.chat.id,
          "✅ تم إرسال ردك.\n💬 الجلسة مستمرة معه، يمكنك إرسال رسائل إضافية مباشرة أو /start للعودة.",
      )
      return
    elif message.content_type == "sticker":
      sent = bot.send_sticker(
          original_sender_id,
          message.sticker.file_id,
          reply_markup=build_channel_markup(),
      )
      follow = bot.send_message(
          original_sender_id,
          f"{reply_prefix}{reply_suffix}",
          reply_markup=markup,
      )
      save_reply_link(follow.message_id, message.from_user.id, replier_code)
      data["total_replies"] += 1
      save_data()
      send_bot_msg(
          message.chat.id,
          "✅ تم إرسال ردك.\n💬 الجلسة مستمرة معه، يمكنك إرسال رسائل إضافية مباشرة أو /start للعودة.",
      )
      return
    else:
      return

    save_reply_link(sent.message_id, message.from_user.id, replier_code)
    data["total_replies"] += 1
    save_data()
    send_bot_msg(
        message.chat.id,
        "✅ تم إرسال ردك.\n💬 الجلسة مستمرة معه، يمكنك إرسال رسائل إضافية مباشرة أو /start للعودة.",
    )
  except Exception:
    send_bot_msg(message.chat.id, "تعذر إرسال الرد.")


@bot.message_handler(
    content_types=[
        "text",
        "photo",
        "voice",
        "video",
        "audio",
        "document",
        "video_note",
        "sticker",
    ],
    func=lambda m: m.reply_to_message is None,
)
def handle_unreplied_message(message):
  if message.text and message.text.startswith("/"):
    return

  if not is_subscribed(message.from_user.id):
    send_force_sub_prompt(message.chat.id)
    return

  notify_owner_if_new_user(message.from_user)
  active_target = get_active_target(message.from_user.id)
  if active_target:
    deliver_confession_to_target(message, active_target)
    return

  send_bot_msg(
      message.chat.id,
      "💡 لا توجد جلسة مراسلة نشطة حالياً.\n"
      "▫️ لمراسلة شخص، افتح رابط صارحني الخاص به.\n"
      "▫️ للرد على رسالة سابقة، اعمل <b>رد (Reply)</b> عليها.\n"
      "▫️ وللحصول على رابطك الخاص أرسل /start.",
      parse_mode="HTML",
  )


print("البوت يعمل...")
while True:
  try:
    bot.infinity_polling(
        skip_pending=True, timeout=20, long_polling_timeout=20
    )
  except Exception as e:
    print(f"انقطع الاتصال مؤقتاً، إعادة المحاولة خلال 5 ثوانٍ... السبب: {e}")
    time.sleep(5)
