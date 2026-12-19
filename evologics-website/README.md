# EVOLOGICS website

## Upload this
**`index.html`** is the whole website in one file: styles, scripts, font, logo and images are all inside it.
Upload it to any static host (Netlify Drop, Vercel, GitHub Pages, cPanel / Hostinger file manager) and it works.
The only thing it loads from the internet is three.js for the 3D gear section
(cdnjs.cloudflare.com). If that can't load, the section shows a still image instead.

## Contact details
Already set: WhatsApp +91 81491 54236, evologicsgc@gmail.com, LinkedIn linkedin.com/in/evologicsgc, Instagram @evo3.d.
To change them, search `source/page.html` for `WHATSAPP_NUMBER` / `CONTACT_EMAIL` and the visible text, then run `python build.py`.

## Still to do
- Swap the demonstration renders for real photos when you have them (`assets/renders/`, same file names)
- Check the "Our approach" and "Why work with us" wording matches how you actually work

The quote form has no server behind it: it validates the fields, then lets the visitor send the enquiry
on WhatsApp or by email, or copy it. To receive submissions directly, connect a form service (e.g. Formspree) later.

## Editing
Edit the files in `source/`, then rebuild the single file:
```
cd source
pip install pillow
python build.py
```
- `page.html`: the page (layout, text, styles, main script)
- `laminar.js`: the generative line art (hero and quote background)
- `forge.js`: the 3D gear in the hero and the "One part, three stages" section (three.js)

### Hero art seed
In `page.html`, search for `HERO_ART = {seed: 108`. Change the seed (and `QUOTE_ART` for the quote section).
Use `explorer/index.html` to try seeds, speeds, line counts and colours first.

## Brand palette
| Name | Hex | Use |
|---|---|---|
| Industrial black | #171717 | Text, buttons, dark sections |
| Concrete grey | #777777 | Secondary surfaces |
| Soft white | #F5F5F2 | Main background, navigation |
| Burnt copper | #B66B45 | Accent only (icons, dots, underlines, focus) |
| Industrial silver | #B7B7B2 | Borders, dividers |
| Charcoal | #292929 | Cards, footer |

## Folder contents
- `index.html`: the finished website (upload this)
- `source/`: editable source and `build.py`
- `assets/renders/`: product renders (WebP), `assets/logo/`: traced logo SVGs, `assets/fonts/`: Inter (SIL Open Font License)
- `explorer/`: the Laminar Toolpaths seed explorer and its algorithmic philosophy
- `tools/blender/`: Python scripts that generated the renders (need the `bpy` package)
