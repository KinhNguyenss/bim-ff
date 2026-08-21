import asyncio
from playwright.async_api import async_playwright

USER_DATA_DIR = "./garena_browser_session"
TARGET_URL = "https://congdong.ff.garena.vn/tinh-diem"

async def main():
    async with async_playwright() as p:
        print("Đang mở trình duyệt để lưu phiên đăng nhập...")
        context = await p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA_DIR,
            headless=False,
            viewport={"width": 1280, "height": 720},
            args=["--start-maximized"]
        )
        
        page = context.pages[0] if context.pages else await context.new_page()
        
        try:
            await page.goto(TARGET_URL)
        except Exception as e:
            print(f"Lưu ý: {e}")
        
        print("\n" + "="*50)
        print("👉 Trình duyệt đã mở đúng trang: congdong.ff.garena.vn/tinh-diem")
        print("👉 Hãy ĐĂNG NHẬP tài khoản Garena của bạn.")
        print("👉 SAU KHI ĐĂNG NHẬP THÀNH CÔNG: Chỉ cần TỰ TAY BẤM NÚT ĐÓNG CỬA SỔ (dấu X) là xong.")
        print("="*50 + "\n")
        
        # Giữ cửa sổ mở để bạn đăng nhập
        while context.pages:
            await asyncio.sleep(1)
            
        print("✅ Đã lưu phiên đăng nhập vĩnh viễn vào thư mục garena_browser_session!")

if __name__ == "__main__":
    asyncio.run(main())