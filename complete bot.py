import discord
from discord.ext import commands
from discord import app_commands
import json, os, random, time, datetime, io
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont

# ================= TOKEN =================
load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

# ================= BOT =================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)
tree = bot.tree

# ================= FILES =================
for file in ["data.json", "roles.json"]:
    if not os.path.exists(file):
        with open(file, "w") as f:
            json.dump({}, f)

def load(file): return json.load(open(file))
def save(file, data): json.dump(data, open(file, "w"), indent=4)

# ================= USER INIT =================
def ensure_user(uid):
    data = load("data.json")
    uid = str(uid)
    if uid not in data:
        data[uid] = {"xp":0,"level":0,"coins":0}
        save("data.json", data)
    return data

# ================= XP SYSTEM =================
xp_cd = {}

@bot.event
async def on_message(message):
    if message.author.bot: return

    data = ensure_user(message.author.id)
    uid = str(message.author.id)

    now = time.time()
    if uid not in xp_cd or now - xp_cd[uid] > 5:
        data[uid]["xp"] += random.randint(5,10)
        xp_cd[uid] = now

    # LEVEL UP
    leveled = False
    while data[uid]["xp"] >= 100:
        data[uid]["xp"] -= 100
        data[uid]["level"] += 1
        leveled = True

    save("data.json", data)

    # LEVEL ROLE SYSTEM
    roles = load("roles.json")
    gid = str(message.guild.id)

    if gid in roles:
        lvl = data[uid]["level"]

        async def give(role_id):
            role = message.guild.get_role(role_id)
            if role and role not in message.author.roles:
                await message.author.add_roles(role)

        if lvl >= 20: await give(roles[gid]["lvl20"])
        if lvl >= 40: await give(roles[gid]["lvl40"])
        if lvl >= 60: await give(roles[gid]["lvl60"])

    if leveled:
        await message.channel.send(f"🎉 {message.author.mention} leveled up!")

    await bot.process_commands(message)

# ================= JOIN ROLE =================
@bot.event
async def on_member_join(member):
    roles = load("roles.json")
    gid = str(member.guild.id)

    if gid in roles:
        role = member.guild.get_role(roles[gid]["member"])
        if role:
            await member.add_roles(role)

# ================= BOOST ROLE FIX =================
@bot.event
async def on_member_update(before, after):

    roles = load("roles.json")
    gid = str(after.guild.id)

    if gid not in roles:
        return

    # detect boost start
    if not before.premium_since and after.premium_since:
        vip = after.guild.get_role(roles[gid]["vip"])
        if vip:
            await after.add_roles(vip)

    # manager role (10 boosts server total)
    if after.guild.premium_subscription_count >= 10:
        manager = after.guild.get_role(roles[gid]["manager"])
        if manager and manager not in after.roles:
            await after.add_roles(manager)

# ================= /SET AUTOROLES =================
@tree.command(name="set_autoroles")
async def set_autoroles(interaction: discord.Interaction,
                       member_role: discord.Role,
                       lvl20: discord.Role,
                       lvl40: discord.Role,
                       lvl60: discord.Role,
                       vip: discord.Role,
                       manager: discord.Role):

    roles = load("roles.json")
    roles[str(interaction.guild.id)] = {
        "member": member_role.id,
        "lvl20": lvl20.id,
        "lvl40": lvl40.id,
        "lvl60": lvl60.id,
        "vip": vip.id,
        "manager": manager.id
    }
    save("roles.json", roles)

    await interaction.response.send_message("✅ Autoroles Set!")

# ================= WORK =================
work_cd = {}

@tree.command(name="work")
async def work(interaction: discord.Interaction):

    uid = str(interaction.user.id)
    data = ensure_user(uid)

    now = datetime.datetime.utcnow()

    if uid in work_cd:
        if (now - work_cd[uid]).total_seconds() < 86400:
            return await interaction.response.send_message("⏳ 24h cooldown")

    q = random.choice([
        ("Capital of Japan?", ["Tokyo","Seoul","Beijing","Bangkok"],0),
        ("2x5=?", ["10","8","6","12"],0),
        ("Water formula?", ["H2O","CO2","O2","NaCl"],0)
    ])

    options = "\n".join([f"{i+1}. {o}" for i,o in enumerate(q[1])])
    await interaction.response.send_message(f"❓ {q[0]}\n\n{options}")

    def check(m): return m.author.id == interaction.user.id

    try:
        msg = await bot.wait_for("message", timeout=30, check=check)

        if int(msg.content)-1 == q[2]:
            data[str(uid)]["coins"] += 100
            work_cd[uid] = now
            save("data.json", data)
            await interaction.followup.send("✅ Correct! +100 coins")
        else:
            await interaction.followup.send("❌ Wrong")
    except:
        await interaction.followup.send("⏰ Time up")

# ================= BALANCE =================
@tree.command(name="balance")
async def balance(interaction: discord.Interaction, user: discord.Member=None):
    user = user or interaction.user
    data = ensure_user(user.id)
    await interaction.response.send_message(f"💰 {user.mention}: {data[str(user.id)]['coins']}")

# ================= RANK =================
async def rank_card(user, lvl, xp):
    img = Image.new("RGB",(800,250),(255,230,0))
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle((180,20,780,230),25,fill=(135,206,250))
    draw.text((200,40), user.name, fill="black")
    draw.text((200,90), f"LEVEL: {lvl}", fill="black")
    draw.text((200,120), f"XP: {xp}/100", fill="black")

    avatar_bytes = io.BytesIO(await user.display_avatar.read())
    avatar = Image.open(avatar_bytes).resize((120,120))

    mask = Image.new("L",(120,120),0)
    ImageDraw.Draw(mask).ellipse((0,0,120,120),fill=255)
    avatar.putalpha(mask)

    img.paste(avatar,(40,60),avatar)

    buf = io.BytesIO()
    img.save(buf,"PNG")
    buf.seek(0)
    return buf

@tree.command(name="rank")
async def rank(interaction: discord.Interaction, user: discord.Member=None):
    user = user or interaction.user
    data = ensure_user(user.id)

    img = await rank_card(user, data[str(user.id)]["level"], data[str(user.id)]["xp"])
    await interaction.response.send_message(file=discord.File(img,"rank.png"))

# ================= LEADERBOARD =================
@tree.command(name="leaderboard")
async def leaderboard(interaction: discord.Interaction):

    data = load("data.json")
    members = interaction.guild.members

    board = []

    for m in members:
        if m.bot: continue
        uid = str(m.id)
        if uid not in data:
            data[uid] = {"xp":0,"level":0,"coins":0}
        board.append((m, data[uid]))

    board.sort(key=lambda x: x[1]["coins"], reverse=True)

    text = "🏆 LEADERBOARD\n━━━━━━━━━━━━━━\n"

    for i,(m,d) in enumerate(board):
        text += f"{i+1}. {m.name} | LVL {d['level']} | {d['coins']}💰\n"

    save("data.json", data)
    await interaction.response.send_message(text)

# ================= COMMAND LIST =================
@tree.command(name="ravi_list")
async def ravi_list(interaction: discord.Interaction):
    await interaction.response.send_message("""
📜 COMMAND LIST

🎮 /work
💰 /balance
📊 /rank
🏆 /leaderboard
⚙️ /setup
🛡 /set_autoroles
""")

# ================= SETUP =================
@tree.command(name="setup")
async def setup(interaction: discord.Interaction):
    guild = interaction.guild

    await interaction.response.send_message("⚙️ Setting up...", ephemeral=True)

    await guild.create_role(name="Member")
    await guild.create_role(name="Moderator")

    cat = await guild.create_category("GENERAL")
    await guild.create_text_channel("chat", category=cat)

    await interaction.followup.send("✅ Setup Done!")

# ================= READY =================
@bot.event
async def on_ready():
    await tree.sync()
    print("BOT READY")

bot.run(TOKEN)