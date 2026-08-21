import asyncio
from playwright.async_api import async_playwright

USER_DATA_DIR = "./garena_browser_session"

async def login_and_save():
    print("🚀 Đang mở trình duyệt để lưu phiên đăng nhập...")
    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA_DIR,
            headless=False,
            args=["--disable-blink-features=AutomationControlled"]
        )
        page = await context.new_page()
        await page.goto("https://congdong.ff.garena.vn/tinh-diem")

        print("\n" + "="*50)
        print("👉 HƯỚNG DẪN ĐĂNG NHẬP:")
        print("1. Nhìn vào cửa sổ Chrome vừa mở ra.")
        print("2. Bấm vào nút 'ĐĂNG NHẬP' ở góc trên bên phải màn hình.")
        print("3. Đăng nhập tài khoản Garena của bạn.")
        print("4. Sau khi đăng nhập thành công và thấy tên tài khoản của bạn trên web, hãy nhập UID và bấm nút TÌM KIẾM thử 1 lần.")
        print("5. Đợi 10 giây rồi đóng cửa sổ Chrome lại.")
        print("="*50 + "\n")

        # Giữ cửa sổ mở trong 3 phút để bạn đăng nhập
        await asyncio.sleep(180)
        await context.close()
        print("✅ Đã lưu phiên đăng nhập thành công vào garena_browser_session!")

if __name__ == "__main__":
    asyncio.run(login_and_save())