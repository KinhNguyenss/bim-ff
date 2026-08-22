import asyncio
from playwright.async_api import async_playwright

USER_DATA_DIR = "./garena_browser_session"

async def main():
    print("=" * 50)
    print("🚀 Đang mở trình duyệt để lưu phiên Garena...")
    print("👉 Hãy đăng nhập tài khoản Garena trên cửa sổ vừa hiện ra.")
    print("=" * 50)

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA_DIR,
            headless=False,
            args=["--disable-blink-features=AutomationControlled"]
        )
        page = await context.new_page()
        await page.goto("https://congdong.ff.garena.vn/tinh-diem")
        
        input("\n👉 Sau khi đã đăng nhập xong trên web, nhấn ENTER tại đây để lưu: ")
        await context.close()
        print("\n✅ Đã lưu phiên đăng nhập thành công!")

if __name__ == "__main__":
    asyncio.run(main())
