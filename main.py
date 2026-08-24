import discord
from discord.ext import commands
from discord import app_commands
import asyncio
import os
from dotenv import load_dotenv

from garena_api import get_room_results_async
from image_builder import draw_leaderboard


# ============================================================
# CONFIG
# ============================================================

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")

if not TOKEN:
    raise RuntimeError(
        "❌ Không tìm thấy DISCORD_TOKEN trong file .env"
    )


# ============================================================
# BOT
# ============================================================

intents = discord.Intents.default()

bot = commands.Bot(
    command_prefix="!",
    intents=intents
)


# ============================================================
# READY
# ============================================================

@bot.event
async def on_ready():

    print()
    print("========================================")
    print(f"🚀 Bot online: {bot.user}")
    print("========================================")

    try:

        synced = await bot.tree.sync()

        print(
            f"✅ Đã sync {len(synced)} lệnh"
        )

    except Exception as e:

        print(
            f"❌ Lỗi sync command: "
            f"{type(e).__name__}: {e}"
        )

    print(
        "🚀 Bot đã sẵn sàng!"
    )

    print(
        "========================================"
    )


# ============================================================
# /TINHDIEM
# ============================================================

@bot.tree.command(
    name="tinhdiem",
    description=(
        "Tính tổng điểm và xuất ảnh "
        "bảng xếp hạng tự động"
    )
)
@app_commands.describe(
    player_id=(
        "UID của 1 người chơi "
        "bất kỳ trong phòng đấu"
    ),

    gio_bat_dau=(
        "Thời gian bắt đầu "
        "(Ví dụ: 24/08 13:00)"
    ),

    gio_ket_thuc=(
        "Thời gian kết thúc "
        "(Ví dụ: 24/08 15:00)"
    )
)
async def tinhdiem(
    interaction: discord.Interaction,
    player_id: str,
    gio_bat_dau: str,
    gio_ket_thuc: str
):

    print()
    print("========================================")
    print("📥 NHẬN LỆNH /TINHDIEM")
    print(f"🔍 UID: {player_id}")
    print(f"⏰ Start: {gio_bat_dau}")
    print(f"⏰ End: {gio_ket_thuc}")
    print("========================================")


    # ========================================================
    # ACKNOWLEDGE INTERACTION
    # ========================================================

    try:

        # ----------------------------------------------------
        # Nếu chưa response -> defer
        # ----------------------------------------------------

        if not interaction.response.is_done():

            await interaction.response.defer(
                thinking=True
            )

            print(
                "✅ Interaction đã được defer"
            )

        else:

            print(
                "⚠️ Interaction đã được acknowledge "
                "trước đó -> không defer lần nữa"
            )

    except discord.InteractionResponded:

        print(
            "⚠️ InteractionResponded: "
            "interaction đã được acknowledge."
        )

    except discord.HTTPException as e:

        print(
            f"❌ Lỗi khi defer interaction: "
            f"{e}"
        )

        # Nếu Discord báo 40060 thì interaction
        # đã được acknowledge -> tiếp tục xử lý.
        if getattr(e, "code", None) == 40060:

            print(
                "ℹ️ Discord 40060: "
                "interaction đã được acknowledge."
            )

        else:

            return

    except Exception as e:

        print(
            f"❌ Lỗi defer không xác định: "
            f"{type(e).__name__}: {e}"
        )

        return


    # ========================================================
    # GỌI GARENA API
    # ========================================================

    try:

        print()
        print(
            "🔎 BẮT ĐẦU TÌM TRẬN..."
        )

        data = await get_room_results_async(

            player_id,

            gio_bat_dau,

            gio_ket_thuc

        )

        print(
            "✅ Đã lấy xong dữ liệu Garena"
        )


        # ----------------------------------------------------
        # ĐỌC DATA
        # ----------------------------------------------------

        if not isinstance(
            data,
            dict
        ):

            print(
                "❌ Garena API không trả về dict"
            )

            data = {}


        results = data.get(
            "results",
            []
        )

        total_matches = data.get(
            "total_matches",
            0
        )

        match_booyahs = data.get(
            "match_booyahs",
            []
        )


        print(
            f"📊 Số trận: "
            f"{total_matches}"
        )

        print(
            f"📊 Số kết quả: "
            f"{len(results)}"
        )


        # ====================================================
        # KHÔNG CÓ TRẬN
        # ====================================================

        if not results:

            print(
                "⚠️ KHÔNG TÌM THẤY TRẬN"
            )


            embed_err = discord.Embed(

                title=(
                    "❌ Không tìm thấy "
                    "dữ liệu trận đấu"
                ),

                description=(

                    "**Có thể do:**\n\n"

                    "1️⃣ UID nhập chưa chính xác "
                    "hoặc không có trong phòng đấu.\n\n"

                    "2️⃣ Khung giờ chưa bao trọn "
                    "thời gian diễn ra trận đấu.\n\n"

                    "3️⃣ Phiên đăng nhập "
                    "Garena chưa hợp lệ.\n\n"

                    "4️⃣ Garena chưa trả "
                    "dữ liệu trận đấu."

                ),

                color=discord.Color.red()

            )


            embed_err.add_field(

                name="🔍 UID",

                value=(
                    f"`{player_id}`"
                ),

                inline=False

            )


            embed_err.add_field(

                name="⏰ Thời gian",

                value=(

                    f"`{gio_bat_dau}` "
                    f"➜ "
                    f"`{gio_ket_thuc}`"

                ),

                inline=False

            )


            embed_err.set_footer(

                text=(
                    "Garena API không trả "
                    "được trận đấu"
                )

            )


            try:

                await interaction.followup.send(

                    embed=embed_err

                )

                print(
                    "✅ Đã gửi thông báo "
                    "không tìm thấy trận."
                )

            except Exception as send_error:

                print(
                    "❌ Không gửi được "
                    "thông báo Discord:"
                )

                print(
                    send_error
                )

            return


        # ====================================================
        # TẠO ẢNH BXH
        # ====================================================

        print()
        print(
            "🎨 ĐANG TẠO ẢNH BXH..."
        )


        image_buffer = await asyncio.to_thread(

            draw_leaderboard,

            results,

            time_str=gio_bat_dau,

            match_booyahs=match_booyahs

        )


        print(
            "✅ Đã tạo ảnh BXH"
        )


        # ====================================================
        # KIỂM TRA IMAGE BUFFER
        # ====================================================

        if image_buffer is None:

            raise RuntimeError(
                "draw_leaderboard() "
                "trả về None"
            )


        # ====================================================
        # FILE DISCORD
        # ====================================================

        file = discord.File(

            fp=image_buffer,

            filename="bang_xep_hang.png"

        )


        # ====================================================
        # EMBED
        # ====================================================

        embed = discord.Embed(

            title=(
                "🏆 BẢNG TỔNG KẾT ĐIỂM "
                "THI ĐẤU FREE FIRE"
            ),

            description=(

                f"🔍 **UID Tra cứu:** "
                f"`{player_id}`\n"

                f"🎮 **Tổng số trận:** "
                f"`{total_matches} Trận`\n"

                f"⏰ **Khung giờ:** "
                f"`{gio_bat_dau}` ➜ "
                f"`{gio_ket_thuc}`"

            ),

            color=discord.Color.gold()

        )


        embed.set_image(

            url=(
                "attachment://"
                "bang_xep_hang.png"
            )

        )


        embed.set_footer(

            text=(
                "Hệ thống tự động "
                "tính điểm Esports"
            )

        )


        # ====================================================
        # GỬI KẾT QUẢ
        # ====================================================

        print()
        print(
            "📤 ĐANG GỬI KẾT QUẢ DISCORD..."
        )


        await interaction.followup.send(

            embed=embed,

            file=file

        )


        print(
            "✅ GỬI KẾT QUẢ THÀNH CÔNG"
        )

        print(
            "========================================"
        )


    # ========================================================
    # LỖI XỬ LÝ
    # ========================================================

    except Exception as e:

        print()
        print(
            "========================================"
        )

        print(
            "❌ LỖI /TINHDIEM"
        )

        print(
            f"Loại lỗi: "
            f"{type(e).__name__}"
        )

        print(
            f"Chi tiết: "
            f"{e}"
        )

        print(
            "========================================"
        )


        # ----------------------------------------------------
        # Gửi lỗi qua followup
        # ----------------------------------------------------

        try:

            await interaction.followup.send(

                (
                    "⚠️ **Có lỗi xảy ra khi "
                    "xử lý lệnh:**\n"
                    f"`{type(e).__name__}: {e}`"
                )

            )

        except discord.NotFound:

            print(
                "❌ Interaction không còn tồn tại."
            )

        except discord.HTTPException as send_error:

            print(
                "❌ Không thể gửi lỗi Discord:"
            )

            print(
                send_error
            )

        except Exception as send_error:

            print(
                "❌ Lỗi gửi thông báo:"
            )

            print(
                send_error
            )


# ============================================================
# RUN BOT
# ============================================================

if __name__ == "__main__":

    print(
        "🚀 Đang khởi động Discord Bot..."
    )

    bot.run(TOKEN)
