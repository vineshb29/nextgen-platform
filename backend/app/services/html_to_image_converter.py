"""
HTML to Image Converter for PowerPoint
Renders HTML slides as high-quality images to preserve design
"""

import asyncio
import base64
import io
import logging
from pathlib import Path
from typing import List, Dict, Optional
from PIL import Image

logger = logging.getLogger(__name__)


class HTMLToImageConverter:
    """
    Converts HTML slides to images using headless browser rendering
    Preserves the full HTML design including styling, animations, colors
    """
    
    def __init__(self):
        self.browser = None
        self.use_playwright = self._check_playwright_available()
    
    def _check_playwright_available(self) -> bool:
        """Check if playwright is installed"""
        try:
            import playwright
            return True
        except ImportError:
            logger.warning("Playwright not installed. Will use fallback method.")
            return False
    
    async def _render_html_with_playwright(self, html: str, width: int = 1280, height: int = 720) -> bytes:
        """Render HTML to PNG using Playwright"""
        from playwright.async_api import async_playwright
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page(viewport={'width': width, 'height': height})
            
            # Set HTML content
            await page.set_content(html, wait_until='networkidle')
            
            # Wait for any animations/rendering
            await page.wait_for_timeout(500)
            
            # Take screenshot
            screenshot_bytes = await page.screenshot(
                type='png',
                full_page=False,
                clip={'x': 0, 'y': 0, 'width': width, 'height': height}
            )
            
            await browser.close()
            return screenshot_bytes
    
    def _render_html_with_imgkit(self, html: str, width: int = 1280, height: int = 720) -> bytes:
        """Fallback: Render HTML to PNG using imgkit/wkhtmltoimage"""
        try:
            import imgkit
            
            options = {
                'format': 'png',
                'width': width,
                'height': height,
                'enable-local-file-access': None,
                'quality': 100
            }
            
            img_bytes = imgkit.from_string(html, False, options=options)
            return img_bytes
        except Exception as e:
            logger.error(f"imgkit rendering failed: {e}")
            raise
    
    def _render_html_simple_fallback(self, html: str, width: int = 1280, height: int = 720) -> bytes:
        """
        Simple fallback: Create a placeholder image with text
        Used when no rendering engine is available
        """
        from PIL import Image, ImageDraw, ImageFont
        
        # Create blank image with white background
        img = Image.new('RGB', (width, height), color='white')
        draw = ImageDraw.Draw(img)
        
        # Extract title from HTML
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, 'html.parser')
        title = soup.find('h1')
        title_text = title.get_text(strip=True) if title else "Slide Content"
        
        # Draw warning message
        try:
            font_large = ImageFont.truetype("arial.ttf", 40)
            font_small = ImageFont.truetype("arial.ttf", 20)
        except:
            font_large = ImageFont.load_default()
            font_small = ImageFont.load_default()
        
        # Draw Company blue box at top
        draw.rectangle([(0, 0), (width, 100)], fill='#2A8FBD')
        
        # Draw title
        draw.text((50, 30), title_text, fill='white', font=font_large)
        
        # Draw warning
        draw.text((50, 200), "⚠ HTML rendering engine not available", fill='#FF6B6B', font=font_small)
        draw.text((50, 240), "Install playwright for full HTML design rendering:", fill='#666666', font=font_small)
        draw.text((50, 270), "pip install playwright && playwright install chromium", fill='#666666', font=font_small)
        
        # Save to bytes
        img_bytes = io.BytesIO()
        img.save(img_bytes, format='PNG', quality=95)
        return img_bytes.getvalue()
    
    def render_html_to_image(
        self, 
        html: str, 
        width: int = 1280, 
        height: int = 720
    ) -> bytes:
        """
        Render HTML to PNG image
        
        Args:
            html: HTML string to render
            width: Image width in pixels (default 1280 for 16:9)
            height: Image height in pixels (default 720 for 16:9)
        
        Returns:
            PNG image as bytes
        """
        logger.info(f"Rendering HTML to image ({width}x{height})")
        
        try:
            if self.use_playwright:
                # Use async playwright
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                img_bytes = loop.run_until_complete(
                    self._render_html_with_playwright(html, width, height)
                )
                loop.close()
                return img_bytes
            else:
                # Try imgkit as fallback
                try:
                    return self._render_html_with_imgkit(html, width, height)
                except:
                    logger.warning("imgkit not available, using simple fallback")
                    return self._render_html_simple_fallback(html, width, height)
        
        except Exception as e:
            logger.error(f"HTML rendering failed: {e}", exc_info=True)
            # Use simple fallback
            return self._render_html_simple_fallback(html, width, height)
    
    def render_multiple_html_slides(
        self, 
        html_slides: List[Dict],
        width: int = 1280,
        height: int = 720
    ) -> List[bytes]:
        """
        Render multiple HTML slides to images
        
        Args:
            html_slides: List of dicts with 'html' key
            width: Image width
            height: Image height
        
        Returns:
            List of PNG images as bytes
        """
        images = []
        total = len(html_slides)
        
        logger.info(f"Rendering {total} HTML slides to images...")
        
        for idx, slide_data in enumerate(html_slides, 1):
            logger.info(f"Rendering slide {idx}/{total}")
            html = slide_data.get('html', '')
            
            try:
                img_bytes = self.render_html_to_image(html, width, height)
                images.append(img_bytes)
            except Exception as e:
                logger.error(f"Failed to render slide {idx}: {e}")
                # Add placeholder image
                img_bytes = self._render_html_simple_fallback(html, width, height)
                images.append(img_bytes)
        
        logger.info(f"Successfully rendered {len(images)}/{total} slides")
        return images
    
    def save_images_to_files(
        self, 
        images: List[bytes], 
        output_dir: str = "output",
        prefix: str = "slide"
    ) -> List[str]:
        """
        Save rendered images to files
        
        Returns:
            List of file paths
        """
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)
        
        file_paths = []
        for idx, img_bytes in enumerate(images, 1):
            file_path = output_path / f"{prefix}_{idx:02d}.png"
            with open(file_path, 'wb') as f:
                f.write(img_bytes)
            file_paths.append(str(file_path))
            logger.info(f"Saved: {file_path}")
        
        return file_paths


# Utility function for quick testing
def test_html_rendering():
    """Test HTML rendering with sample slide"""
    converter = HTMLToImageConverter()
    
    test_html = """
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body { 
                width: 1280px; 
                height: 720px; 
                margin: 0;
                background: linear-gradient(135deg, #2A8FBD 0%, #3F8F5A 100%);
                display: flex;
                align-items: center;
                justify-content: center;
                font-family: Arial, sans-serif;
            }
            h1 {
                color: white;
                font-size: 60px;
                text-align: center;
            }
        </style>
    </head>
    <body>
        <h1>HTML Rendering Test</h1>
    </body>
    </html>
    """
    
    img_bytes = converter.render_html_to_image(test_html)
    
    # Save test image
    with open('test_render.png', 'wb') as f:
        f.write(img_bytes)
    
    print(f"✅ Test image saved: test_render.png ({len(img_bytes)} bytes)")


if __name__ == "__main__":
    test_html_rendering()
