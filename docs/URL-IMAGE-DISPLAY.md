# URL & Image Display Guide for WebUI Chat

**Date:** 2026-12-13  
**Status:** ✅ Implemented and Available

## Overview

This guide explains how to get the best results when asking about products, items, or any visual content from URLs in WebUI chat conversations.

## What's New

The `fetch_url` tool has been enhanced with a new **`fetch_with_images`** function that extracts not just text content, but also relevant images from web pages (product photos, og:image tags, gallery images, etc.).

This means you can now:
- Ask about products from any URL and see actual product images inline
- Get visual context when researching items online
- Browse products with embedded previews instead of just text descriptions

## How to Use It

### For Users: Asking About Products

Simply ask normally! The AI will automatically use the enhanced capabilities when appropriate. Examples:

**Good prompts:**
- "What does this look like? [URL]"
- "Can you show me images of this product? [URL]"  
- "Tell me about this item and show me pictures: [URL]"
- "I'm interested in this product from [store URL] - can you describe it and show images?"

**The AI will:**
1. Use `fetch_with_images` to extract both content and images
2. Display product images inline using markdown format
3. Provide text descriptions alongside visuals
4. Give you direct links to purchase if relevant

### For Developers/Power Users: Using the Tools Directly

The `fetch_url` tool now provides two functions:

#### 1. `fetch(url: str) -> str`
**Purpose:** Fetches URL and returns text content only  
**Use when:** You need clean text data, weather info, documentation, articles  
**Returns:** Plain text content of the webpage

```python
# Example usage in tool calls
result = await fetch("https://example.com/article")
```

#### 2. `fetch_with_images(url: str) -> str`
**Purpose:** Fetches URL and extracts both text AND images  
**Use when:** Discussing products, browsing shopping sites, needing visual context  
**Returns:** JSON structure with:
- `title`: Page title
- `description`: Meta description  
- `text`: Clean text content (limited to 5000 chars)
- `images`: Array of image objects with url, type, and priority
- `source_url`: Original URL

```python
# Example usage in tool calls
result = await fetch_with_images("https://store.example.com/product/123")
# Returns JSON with text and extracted images
```

## Image Extraction Capabilities

The enhanced tool extracts images from multiple sources (in priority order):

1. **Open Graph Images** (`og:image` meta tags) - Highest priority
   - Usually the main product photo or featured image
   - Most e-commerce sites include these

2. **Product-Specific Images**
   - Images with classes containing "product", "gallery", etc.
   - Data-src attributes (lazy-loaded images)
   - Product galleries and thumbnails

3. **Main Content Images**
   - Larger images (>100x100 pixels)
   - Excludes icons, logos, avatars, ads
   - Up to 10 highest-quality images per page

### What Gets Filtered Out

To avoid clutter, the tool automatically skips:
- Small images (<100px width or height)
- Icons and logos
- Avatar images
- Advertisement banners
- Navigation elements
- Non-content decorative images

## Best Practices

### For Product Research

**Do:**
- ✅ Ask naturally about products from URLs
- ✅ Request specific aspects ("show me the red variant")
- ✅ Ask for comparisons between multiple URLs
- ✅ Request price/availability along with visuals

**Don't:**
- ❌ Expect every URL to have extractable images (some sites block scraping)
- ❌ Assume all images will be high-resolution product shots
- ❌ Forget that some sites require JavaScript rendering (use browser tools for those)

### Getting the Best Results

1. **Provide clear context**: Tell the AI what you're looking for
   - "Show me this jacket from different angles"
   - "What colors does this come in? Show images"
   - "Compare these two products visually"

2. **Specify if needed**: If images aren't showing, explicitly ask
   - "Can you also show me the product image?"
   - "Please include visual examples"

3. **Use browser tools for complex sites**: Some modern e-commerce sites need JavaScript
   - The AI can suggest using browser navigation for dynamic content
   - Screenshots work well for heavily JS-dependent sites

## Technical Details

### How It Works Under the Hood

1. **HTTP Request**: Fetches the URL with proper User-Agent headers
2. **HTML Parsing**: Uses BeautifulSoup with lxml parser for robust parsing
3. **Image Detection**: Multi-strategy approach (OG tags, class patterns, size filtering)
4. **URL Resolution**: Converts relative URLs to absolute using urljoin
5. **Deduplication**: Avoids duplicate image entries
6. **Text Cleaning**: Removes scripts, styles, navigation for clean content
7. **Error Handling**: Graceful fallback with helpful error messages

### Supported Image Sources

- Standard `<img>` tags with src/data-src attributes
- Open Graph protocol images (`<meta property="og:image">`)
- Lazy-loaded images (data-src, data-lazy-src)
- Schema.org product markup (where present)
- CSS background images (limited support due to complexity)

### Limitations

1. **JavaScript-heavy sites**: Sites that load content dynamically won't work well
   - Solution: Use browser automation tools instead
   
2. **Anti-scraping measures**: Some sites block automated access
   - Solution: The tool uses realistic User-Agent headers, but some sites still block
   
3. **Image quality**: Extracted images depend on what's available in the HTML
   - Not all sites expose high-res versions in initial HTML
   
4. **Rate limiting**: Be mindful of request frequency to respected sites

## Troubleshooting

### "No images found" message

**Possible causes:**
- Site doesn't use standard image markup
- Content loads via JavaScript after page load
- Site blocks automated requests
- No suitable images on the page

**Solutions:**
- Try asking for specific product information instead
- Use browser tools to navigate and screenshot
- Check if the URL is publicly accessible

### Images not displaying in chat

**Possible causes:**
- Image URLs might be broken or require authentication
- Markdown rendering issue (rare)
- Network connectivity to image source

**Solutions:**
- The AI can provide direct links as fallback
- Try refreshing or checking the URL manually
- Ask for alternative product sources

### Tool returns error

**Common errors and fixes:**
- `Timeout`: Site is slow or blocking → Try again later or use different URL
- `403 Forbidden`: Site blocks bots → Use browser tools instead  
- `404 Not Found`: Invalid URL → Check the URL is correct
- `Parsing error`: Unusual HTML structure → Tool will fall back to text-only mode

## Examples

### Example 1: Product Research

**User:** "I found this winter jacket, can you tell me about it? https://store.com/winter-jacket-123"

**AI Response:**
```
I'll fetch that product page and show you the details with images.

[Uses fetch_with_images tool]

This is a [Product Name] winter jacket from [Store]. Here's what I found:

**Description:**
[Warm, waterproof winter jacket with hood, designed for extreme conditions...]

**Product Images:**
![Winter Jacket Main View](https://store.com/images/jacket-main.jpg)
![Winter Jacket Side View](https://store.com/images/jacket-side.jpg)

**Key Features:**
- Water-resistant material
- Multiple pockets
- Adjustable hood
- Available in sizes S-XXL

**Price:** $199.99
[Buy Here](https://store.com/winter-jacket-123)

Would you like to know more about sizing, reviews, or see it in different colors?
```

### Example 2: Comparison Shopping

**User:** "Compare these two laptops for me: [URL1] and [URL2]"

**AI Response:**
```
I'll fetch both product pages and show you the specifications with images.

[Uses fetch_with_images for both URLs]

## Laptop Comparison

### Option 1: [Laptop Name 1]
![Laptop 1](https://store1.com/images/laptop1.jpg)
- Processor: Intel i7
- RAM: 16GB
- Price: $1,299
[View Product](URL1)

### Option 2: [Laptop Name 2]  
![Laptop 2](https://store2.com/images/laptop2.jpg)
- Processor: AMD Ryzen 7
- RAM: 32GB
- Price: $1,499
[View Product](URL2)

**Recommendation:** Based on your needs for [use case], Option X might be better because...
```

## Related Features

- **Image Generation**: Use ComfyUI integration to generate custom images
  - See `docs/MEDIA-GENERATION.md` for setup
- **Browser Automation**: For complex sites requiring JavaScript
  - Available through oracle-browser MCP server
- **Web Search**: Find products across multiple stores
  - Built-in web search capability

## Feedback & Improvement

This feature was implemented on 2026-12-13 as part of the WebUI media enhancement project. If you encounter issues or have suggestions:

1. Note the specific URL and what happened
2. Check if the site uses unusual technology (heavy JS, anti-bot measures)
3. Report patterns so we can improve extraction logic

---

**Implementation Notes:**
- Enhanced fetch_url tool v2.0 with dual-function capability
- Memory system updated to guide AI toward optimal image display behavior
- Uses BeautifulSoup 4.14.3 + lxml for robust HTML parsing
- Backward compatible: original `fetch` function preserved unchanged
