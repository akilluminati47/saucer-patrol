from PIL import Image, ImageFilter
import os, struct, io

root = r'C:\Users\Mini PC\Documents\_OPENCODE\_WORKSHOP\.aliens'

src = Image.open(os.path.join(root, 'favicon-180.png')).convert('RGBA')

for f in os.listdir(root):
    if f.startswith('favicon') and f != 'favicon-180.png':
        fp = os.path.join(root, f)
        if os.path.isfile(fp):
            os.remove(fp)
            print(f'  DEL {f}')

def add_drop_shadow(img):
    blur = max(2, img.width // 36)
    opacity = min(160, 100 + img.width // 6)
    alpha = img.split()[3]
    pad = int(blur * 3)
    size = img.width + pad * 2
    # shadow = full black silhouette, blurred, centered
    shadow = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    shadow.paste((0, 0, 0, opacity), (pad, pad), alpha)
    shadow = shadow.filter(ImageFilter.GaussianBlur(blur))
    # composite original centered over shadow
    result = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    result.paste(shadow, (0, 0))
    result.paste(img, (pad, pad), img)
    return result.crop((pad, pad, pad + img.width, pad + img.height))

sizes = [16, 32, 64, 128, 180, 256, 512]
for s in sizes:
    resized = src.resize((s, s), Image.LANCZOS)
    shadowed = add_drop_shadow(resized)
    path = os.path.join(root, f'favicon-{s}.png')
    shadowed.save(path, 'PNG')
    print(f'  PNG favicon-{s}.png ({os.path.getsize(path)}B)')

ico_sizes = [16, 32, 64, 128, 256]
ico_entries = []
ico_image_data = b''
data_offset = 6 + 16 * len(ico_sizes)

for s in ico_sizes:
    img = Image.open(os.path.join(root, f'favicon-{s}.png'))
    if img.mode != 'RGBA':
        img = img.convert('RGBA')
    buf = io.BytesIO()
    img.save(buf, 'PNG')
    png_bytes = buf.getvalue()
    buf.close()
    img.close()
    w = 0 if s == 256 else s
    h = 0 if s == 256 else s
    ico_entries.append(struct.pack('<BBBBHHII', w, h, 0, 0, 1, 32, len(png_bytes), data_offset))
    ico_image_data += png_bytes
    data_offset += len(png_bytes)

with open(os.path.join(root, 'favicon.ico'), 'wb') as f:
    f.write(struct.pack('<HHH', 0, 1, len(ico_sizes)))
    for entry in ico_entries: f.write(entry)
    f.write(ico_image_data)
print(f'  ICO favicon.ico ({os.path.getsize(os.path.join(root, "favicon.ico"))}B, {len(ico_sizes)} res)')

img512 = Image.open(os.path.join(root, 'favicon-512.png'))
if img512.mode != 'RGBA': img512 = img512.convert('RGBA')
buf = io.BytesIO()
img512.save(buf, 'PNG')
png512 = buf.getvalue()
buf.close()
img512.close()
with open(os.path.join(root, 'favicon-512.ico'), 'wb') as f:
    f.write(struct.pack('<HHH', 0, 1, 1))
    f.write(struct.pack('<BBBBHHII', 0, 0, 0, 0, 1, 32, len(png512), 6+16))
    f.write(png512)
print(f'  ICO favicon-512.ico ({len(png512)}B)')

src.close()
print('DONE — centered drop shadow')
