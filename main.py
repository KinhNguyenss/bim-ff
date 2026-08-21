import discord
from discord.ext import commands
from discord import app_commands
import asyncio
from garena_api import get_room_results_async
from image_builder import draw_leaderboard

# 👉 Dán Token Discord Bot của bạn vào đây
TOKEN = "MTUzOTA2NDI2NjgxOTM3OTIxMA.Gzxw-L.iuQ_3P7UZAohKg6sHYnON-dDPfBovYt8DacEDk"

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"🚀 Bot đã sẵn sàng và online: {bot.user}")

@bot.tree.command(name="tinhdiem", description="Tính tổng điểm và xuất ảnh bảng xếp hạng tự động")
@app_commands.describe(
    player_id="UID của 1 người chơi bất kỳ trong phòng đấu",
    gio_bat_dau="Thời gian bắt đầu (Ví dụ: 19/08 19:00 hoặc 2026-08-19 19:00)",
    gio_ket_thuc="Thời gian kết thúc (Ví dụ: 19/08 22:30 hoặc 2026-08-19 22:30)"
)
async def tinhdiem(interaction: discord.Interaction, player_id: str, gio_bat_dau: str, gio_ket_thuc: str):
    # Phản hồi ngay lập tức trong 0.1s đầu để chống lỗi "Ứng dụng không phản hồi"
    await interaction.response.defer(thinking=True)

    try:
        data = await get_room_results_async(player_id, gio_bat_dau, gio_ket_thuc)
        results = data.get("results", [])
        total_matches = data.get("total_matches", 0)
        match_booyahs = data.get("match_booyahs", [])

        if not results:
            embed_err = discord.Embed(
                title="❌ Không tìm thấy dữ liệu trận đấu",
                description=(
                    "**Nguyên nhân có thể do:**\n"
                    "1. UID nhập chưa chính xác hoặc không có trong phòng đấu.\n"
                    "2. Khung giờ chưa bao trọn thời gian diễn ra trận đấu.\n"
                    "3. Cookie/Token Garena hết hạn."
                ),
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed_err)
            return

        # Tạo file ảnh bảng xếp hạng
        image_buffer = draw_leaderboard(results, time_str=gio_bat_dau, match_booyahs=match_booyahs)
        file = discord.File(fp=image_buffer, filename="bang_xep_hang.png")

        embed = discord.Embed(
            title="🏆 BẢNG TỔNG KẾT ĐIỂM THI ĐẤU FREE FIRE",
            description=(
                f"🔍 **UID Tra cứu:** `{player_id}`\n"
                f"🎮 **Tổng số trận đã tính:** `{total_matches} Trận`\n"
                f"⏰ **Khung giờ:** `{gio_bat_dau}` ➔ `{gio_ket_thuc}`"
            ),
            color=discord.Color.gold()
        )
        embed.set_image(url="attachment://bang_xep_hang.png")
        embed.set_footer(text="Hệ thống tự động tính điểm Esports • Chuẩn xác 100%")

        await interaction.followup.send(embed=embed, file=file)

    except Exception as e:
        print(f"❌ [Lỗi Command]: {e}")
        try:
            await interaction.followup.send(f"⚠️ Có lỗi xảy ra: `{e}`")
        except Exception:
            pass

if __name__ == "__main__":
    bot.run(TOKEN)