<!-- Changed by Missing Links: lines on Canva plans, uploads, limits and image size are edited (upstream lines 4, 11-13, 26-27, 29, 33, 37, 43, 49, 72, 74, 76-83, 89-90, 92, 95-102, 104, 106, 109, 147, 162, 169-170, 176-177, 185, 206); see NOTICES.md. -->
# Canva Connect API Reference

Base URL: `https://api.canva.com/rest/v1`  
Auth: Bearer token (OAuth 2.0). Scopes needed: `design:content:read`, `design:content:write`, `design:meta:read`, `asset:read`, `asset:write`; for brand templates (Pro, Teams or Enterprise) `brandtemplate:meta:read` to list them and `brandtemplate:content:read` to read their fields.

---

## Table of contents

1. [Tier requirements](#tier-requirements)
2. [Brand templates (Pro, Teams, Enterprise)](#brand-templates-pro-teams-enterprise)
3. [Autofill (Pro, Teams, Enterprise)](#autofill-pro-teams-enterprise)
4. [Design copy (Free)](#design-copy-free)
5. [Asset upload](#asset-upload)
6. [Export](#export)
7. [Error codes](#error-codes)

---

## Tier requirements

| Feature | Free | Pro | Teams | Enterprise |
|---------|------|-----|-------|------------|
| Create designs | ✓ | ✓ | ✓ | ✓ |
| List own designs | ✓ | ✓ | ✓ | ✓ |
| Brand templates (read) | — | ✓ | ✓ | ✓ |
| Autofill brand templates | — | ✓ | ✓ | ✓ |
| Asset upload (brand kit) | — | — | — | ✓ |
| Asset upload (user) | ✓ | ✓ | ✓ | ✓ |

---

## Brand templates (Pro, Teams, Enterprise)

**List brand templates:**
```
GET /brand-templates?query={keyword}&dataset=non_empty
```
Response fields of interest:
- `id` — pass this to autofill
- `title` — human-readable name
- `thumbnail.url` — preview image

**Read a template's fields:** `GET /brand-templates/{id}/dataset`. The keys of `dataset` are
the autofill field names (e.g., "Headline", "ProductName"); each gives its type.

Filter by `title` contains the asset type keyword (e.g., "square post", "story", "email header").

---

## Autofill (Pro, Teams, Enterprise)

Plans as Canva's API reference gave them on 30 Dec 2026 (https://www.canva.dev/docs/connect/api-reference/autofills/create-design-autofill-job/).

Populates a brand template's variable fields and creates a new design:

```
POST /autofills
{
  "brand_template_id": "<template_id>",
  "title": "Summer Sale — Post 1",
  "data": {
    "Headline": { "type": "text", "text": "Summer Sale: 30% off candles" },
    "ProductImage": { "type": "image", "asset_id": "<uploaded_asset_id>" }
  }
}
```

Response: `{ "job": { "id": "<job_id>", "status": "queued" } }`

Poll `GET /autofills/{job_id}` until `status == "success"`. The response
includes `result.design.id` — use this for export.

---

## Design copy (Free)

For a Free account, or when no brand template with data fields suits. The Canva connector's
`copy-design` copies a design on all plans and leaves the original as it is
(https://www.canva.dev/docs/apps/mcp/tools/copy-design/, read 30 Dec 2026).

1. Find the person's own designs: `search-designs`, or `GET /designs?ownership=owned&query={design name}`.
   The connector's search names no ownership filter, so have them confirm the design is their own.
2. Show the top 3; get confirmation of the one to copy. Without `copy-design`, say so **before** they
   pick: they will make each copy in Canva themselves, with one click. `POST /designs` with a size makes
   a blank design, never a copy; its copy option (`type: "design"`) is a preview that may change, so do
   not rely on it.
3. One copy per calendar row, never the original. With `copy-design`: pass the design ID, and in
   `page_numbers` only the pages the post uses. The answer holds the new design's `id` and its edit link:
   give that link back.
4. Without it, ask for one copy per row, each with a name you give, and note the time you ask. **A link
   the person sends is not the copy until Canva says so.** Read the design with `get-design`, or
   `GET /designs/{id}` (a short link first through `resolve-shortlink`;
   https://www.canva.dev/docs/apps/mcp/tools/get-design/, read 31 Dec 2026). It is the copy only if all
   three hold: it was made after you asked (`created_at`), its `id` is not the original's and not another
   row's, and its title is the name you gave. If one fails, it is a design they already had: say which row
   it is, give no link back, and ask for a fresh copy, because the next step replaces its text and photos.
   If you cannot read designs, give no link back either: ask them to open the copy they just made.
5. The person changes the text and photos in Canva and says when done. Then export.

---

## Asset upload

Use for a product photo on the owner's disk that they chose and said yes to sending. A photo
already in Canva is found there (`search-folders`, then `list-folder-items` for images;
https://www.canva.dev/docs/apps/mcp/tools/list-folder-items/, read 31 Dec 2026), never uploaded
again from a file.

One request: the body is the file itself and the name goes in a header
(https://www.canva.dev/docs/apps/rest-apis/reference/assets/create-asset-upload-job/, read 30 Dec 2026).

```
POST /asset-uploads
Content-Type: application/octet-stream
Asset-Upload-Metadata: {"name_base64": "<base64(filename)>"}
Body: <raw file bytes>
```
Response: `{ "job": { "id": "<job_id>", "status": "in_progress" } }`

**Then poll until ready:**
`GET /asset-uploads/{job_id}` → wait for `status == "success"` → capture `asset.id`.

Images: smaller than 50 MB (SVG smaller than 3 MB); JPEG, PNG, HEIC, TIFF, SVG, and single-frame GIF or WebP. Videos: smaller than 500 MB; M4V, MKV, MP4, MPEG, QuickTime and WebM (https://www.canva.dev/docs/apps/rest-apis/reference/assets/, read 30 Dec 2026).

---

## Export

**Why export every design:** the autofill response thumbnail returned at
`design.canva.ai/...` is a short-lived authenticated CDN URL — it expires
within minutes and renders as a broken "Show Image" placeholder if embedded
in a markdown image after expiry. The `POST /exports` output is a
**permanent URL** that's safe to embed in chat previews, attach to HubSpot
posts, and share with the owner.

Always export each design after generation, before showing previews.

```
POST /exports
{
  "design_id": "<design_id>",
  "format": {
    "type": "png",
    "export_quality": "regular",
    "pages": [1]
  }
}
```

Poll `GET /exports/{job_id}` until `status == "success"`. Response includes
`urls[]` — use `urls[0]` as the preview link and HubSpot attachment URL.

**Canva MCP equivalents** (when using Cowork's Canva connector instead of
direct REST):

| Need | MCP tool | Returns |
|------|---------|---------|
| Permanent preview URL | `export-design` | Permanent download URL (safe to embed) |
| Per-page thumbnail (more stable than autofill response, not permanent) | `get-design-thumbnail` | Page thumbnail URL |
| Design metadata only | `get-design` | ID, title, owner, when it was made, page count, thumbnail |
| Upload from owner's machine | `create-upload-url`, then one POST of the file's bytes to the address it returns | `mediaId` of an image, `videoId` of a video |
| Upload from a public web address | `upload-asset-from-url` | `asset_id` (one URL per call) |
| Find designs | `search-designs` | Design IDs and titles |
| Copy a design (all plans) | `copy-design` | The new design and its edit link |
| Brand templates and their fields (Pro and above) | `search-brand-templates`, `get-brand-template-dataset` | Templates; field names |

**Format guidance by channel:**

| Channel | Type | Dimensions |
|---------|------|-----------|
| Instagram feed | `png` | 1080×1080 (square) |
| Instagram story / Reels cover | `png` | 1080×1920 |
| Facebook feed | `png` | 1200×630 |
| Email header | `png` | 600×200 |

---

## Rate limits & generation budgeting

**Limits are per operation**, per user per minute (Canva API reference, read 30 Dec 2026):
create export job 20, create design 20, create upload job 30, create autofill job 60, list
designs or brand templates 100, read an autofill or export job 120, read an upload job 180.

**Cost per design:** ~5 API calls — 1 `POST /autofills` + 1 `POST /exports`
+ ~3 polling rounds (`GET /autofills/{job_id}`, `GET /exports/{job_id}`).
Polling cadence should be 3-5 seconds; faster polling burns quota without
speeding up completion.

**Safe ceiling:** ~12 designs per minute. Each user may also export only 75 times in 5 minutes
(500 in 24 hours), so this leaves 15 of those for retries.

**Recommended pacing (used by Stage 3):**

```
3 candidates per row × 1 row at a time × 30s gap between rows
= 3 designs (~15 API calls) per 30 seconds
= 6 designs / minute, well under the ceiling
```

**Pre-flight budget formula:**

```
total_designs = (Canva-bound rows) × (candidates per row, default 3)
total_api_calls ≈ total_designs × 5
generation_time ≈ (total_designs / 6) minutes
```

**Back-off pattern for `RATE_LIMIT_EXCEEDED`:**

1. First hit in a session → wait 60s, retry that one candidate. Treats
   the error as a transient spike.
2. Second hit in the same session, or any `quota_exceeded` / daily-cap
   error → stop generation and surface progress to the owner. Do not
   retry. The skill asks the owner whether to (a) drop to 1 candidate
   per remaining row, (b) pause and resume in 60 minutes, or (c) stop
   and move to captions with what's already generated.

---

## Error codes

| Code | Meaning | What to do |
|------|---------|-----------|
| `PERMISSION_DENIED` | Scope missing or wrong tier | Check tier; ask user to reconnect Canva with correct scopes |
| `DESIGN_NOT_FOUND` | Wrong design ID | Re-list designs and confirm ID |
| `AUTOFILL_FIELD_NOT_FOUND` | Template field name mismatch | Call `GET /brand-templates/{id}/dataset` and re-read its keys |
| `RATE_LIMIT_EXCEEDED` | Too many requests | First hit: wait 60s, retry once. Second hit: stop and ask owner (see Rate limits above) |
| `JOB_FAILED` | Async job failed | Check `job.error.message`; common cause is oversized asset |
