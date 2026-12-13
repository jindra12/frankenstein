#!/usr/bin/env python3
"""Enhance the fetch_url tool with image extraction capabilities.

Adds a new 'fetch_with_images' function that extracts product images from URLs
using BeautifulSoup, returning structured data with both text and image URLs
in markdown-ready format. Preserves existing 'fetch' functionality.
"""
import json
import os
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from oracle.webui_admin import request, owner_token

os.umask(0o077)

# Enhanced fetch_url tool implementation with image extraction
ENHANCED_TOOL_CONTENT = '''import urllib.request
import json
from html.parser import HTMLParser
from bs4 import BeautifulSoup

class Tools:
    async def fetch(self, url: str) -> str:
        """Fetches a URL and returns the text content."""
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.read().decode("utf-8")
    
    async def fetch_with_images(self, url: str) -> str:
        """Fetches a URL and extracts both text content and images (product photos, og:image, etc).
        
        Returns JSON with:
        - text: Clean text content from the page
        - images: List of image URLs found (og:image, product images, main content images)
        - title: Page title if available
        - description: Meta description if available
        
        Use this when users ask about products, items, or want to see visuals from a webpage.
        """
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                html_content = resp.read().decode("utf-8", errors="ignore")
            
            soup = BeautifulSoup(html_content, "lxml")
            
            # Extract title and description
            title = soup.title.string.strip() if soup.title and soup.title.string else ""
            
            meta_desc = soup.find("meta", attrs={"name": "description"})
            description = meta_desc.get("content", "").strip() if meta_desc else ""
            
            # Extract images from various sources
            images = []
            
            # 1. Open Graph images (highest priority for products)
            og_image = soup.find("meta", property="og:image")
            if og_image and og_image.get("content"):
                img_url = og_image["content"]
                if img_url.startswith("//"):
                    img_url = "https:" + img_url
                elif img_url.startswith("/"):
                    from urllib.parse import urljoin
                    img_url = urljoin(url, img_url)
                images.append({"url": img_url, "type": "og:image", "priority": "high"})
            
            # 2. Product-specific images (schema.org, data attributes)
            product_images = soup.find_all(["img"], class_=lambda x: x and ("product" in x.lower() or "gallery" in x.lower()))
            for img in product_images[:5]:  # Limit to top 5
                src = img.get("src") or img.get("data-src") or img.get("data-lazy-src")
                if src:
                    if src.startswith("//"):
                        src = "https:" + src
                    elif src.startswith("/"):
                        from urllib.parse import urljoin
                        src = urljoin(url, src)
                    # Avoid duplicates
                    if not any(existing["url"] == src for existing in images):
                        images.append({"url": src, "type": "product-image", "priority": "high"})
            
            # 3. Main content images (larger images, excluding icons/logos)
            all_images = soup.find_all("img")
            for img in all_images:
                src = img.get("src") or img.get("data-src")
                if not src:
                    continue
                    
                # Skip small images, icons, logos
                width = img.get("width")
                height = img.get("height")
                if width and height:
                    try:
                        if int(width) < 100 or int(height) < 100:
                            continue
                    except:
                        pass
                
                # Skip obvious non-content images
                alt_text = (img.get("alt") or "").lower()
                class_attr = " ".join(img.get("class", [])).lower()
                if any(skip in alt_text + class_attr for skip in ["icon", "logo", "avatar", "button", "banner-ad"]):
                    continue
                
                if src.startswith("//"):
                    src = "https:" + src
                elif src.startswith("/"):
                    from urllib.parse import urljoin
                    src = urljoin(url, src)
                
                # Avoid duplicates and limit total
                if not any(existing["url"] == src for existing in images) and len(images) < 10:
                    images.append({"url": src, "type": "content-image", "priority": "medium"})
            
            # Extract clean text (remove scripts, styles, etc.)
            for script in soup(["script", "style", "nav", "footer", "header"]):
                script.decompose()
            
            text = soup.get_text(separator="\\n", strip=True)
            # Clean up excessive whitespace
            lines = [line.strip() for line in text.split("\\n") if line.strip()]
            clean_text = "\\n".join(lines[:100])  # Limit to first 100 meaningful lines
            
            result = {
                "title": title,
                "description": description,
                "text": clean_text[:5000],  # Limit text length
                "images": images[:10],  # Top 10 images
                "source_url": url
            }
            
            return json.dumps(result, indent=2, ensure_ascii=False)
            
        except Exception as e:
            error_result = {
                "error": str(e),
                "url": url,
                "suggestion": "Try using the regular fetch function for text-only content, or check if the URL is accessible."
            }
            return json.dumps(error_result, indent=2)
'''

# Get current tool information
print("=== Fetching current fetch_url tool configuration ===")
tools = request(root, '/api/v1/tools/')
current_tool = None
for tool in tools:
    if tool.get('id') == 'fetch_url':
        current_tool = tool
        break

if not current_tool:
    raise SystemExit("fetch_url tool not found")

print(f"Found tool: {current_tool.get('name')}")
print(f"Current functions: {len(current_tool.get('specs', []))}")

# Backup current configuration
backup_dir = root / '.oracle/backups'
backup_dir.mkdir(parents=True, exist_ok=True)
backup_file = backup_dir / 'fetch-url-tool-before-enhancement.json'

if not backup_file.exists():
    backup_data = {
        'id': current_tool.get('id'),
        'name': current_tool.get('name'),
        'content': current_tool.get('content'),
        'meta': current_tool.get('meta'),
        'specs': current_tool.get('specs')
    }
    backup_file.write_text(json.dumps(backup_data, indent=2) + '\n')
    print(f"✓ Backed up current configuration to {backup_file}")

# Prepare update
tool_update = {
    'id': 'fetch_url',
    'name': current_tool.get('name', 'Fetch URL'),
    'content': ENHANCED_TOOL_CONTENT,
    'meta': {
        **current_tool.get('meta', {}),
        'description': 'Fetches web content with optional image extraction for products and visual items. Use fetch_with_images for pages with product photos or visuals.',
        'manifest': current_tool.get('meta', {}).get('manifest', {}),
        'has_user_valves': False
    },
    'access_grants': current_tool.get('access_grants', []),
    'commit_message': 'Enhanced fetch_url tool with image extraction capabilities for product pages'
}

# Update the tool via API
print("\n=== Updating fetch_url tool ===")
try:
    updated = request(root, '/api/v1/tools/id/fetch_url/update', tool_update)
    print(f"✓ Tool updated successfully")
    print(f"  Name: {updated.get('name')}")
    print(f"  Available functions: {len(updated.get('specs', []))}")
    
    # Show the new specs
    if updated.get('specs'):
        print("\n  Functions now available:")
        for spec in updated['specs']:
            print(f"    - {spec.get('name')}: {spec.get('description', '')[:80]}")
            
except Exception as e:
    print(f"✗ Error updating tool: {e}")
    raise

print("\n=== Enhancement Complete ===")
print("The fetch_url tool now includes:")
print("  1. 'fetch' - Original text-only fetching (preserved)")
print("  2. 'fetch_with_images' - Enhanced version with image extraction")
print("\nThe new function extracts product images, og:image tags, and main content images,")
print("returning structured JSON with both text and image URLs in markdown-ready format.")
