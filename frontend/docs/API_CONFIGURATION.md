# API Configuration Guide

## Overview

All backend API URLs are now centralized in `lib/api-config.ts`. This makes it easy to switch between local development and production environments.

## Setup

### Local Development

1. Copy `.env.local.example` to `.env.local`:
   ```bash
   cp .env.local.example .env.local
   ```

2. The default configuration points to `http://localhost:8000`:
   ```bash
   NEXT_PUBLIC_API_URL=http://localhost:8000
   ```

### Production (Vercel)

When deploying to Vercel, set the environment variable in the Vercel dashboard:

1. Go to your project settings in Vercel
2. Navigate to Environment Variables
3. Add the following variable:
   - **Name**: `NEXT_PUBLIC_API_URL`
   - **Value**: Your backend URL (e.g., `https://your-backend.vercel.app`)
   - **Environments**: Production, Preview, Development (select as needed)

## Architecture

### Centralized Configuration (`lib/api-config.ts`)

All API endpoints are defined in one place:

```typescript
import { API_ENDPOINTS } from '@/lib/api-config'

// Use predefined endpoints
fetch(API_ENDPOINTS.CHAT, { ... })
fetch(API_ENDPOINTS.PPT_GENERATE, { ... })
fetch(API_ENDPOINTS.TAX_MEMO_GENERATE, { ... })
```

### Available Endpoints

- `API_ENDPOINTS.CHAT` - Main chat endpoint
- `API_ENDPOINTS.CHAT_STREAM` - Streaming chat endpoint
- `API_ENDPOINTS.PPT_GENERATE` - PowerPoint generation
- `API_ENDPOINTS.PPT_DOWNLOAD` - PowerPoint download
- `API_ENDPOINTS.TAX_MEMO_GENERATE` - Tax memo generation
- And more...

### Custom Endpoints

For custom endpoints not in the predefined list:

```typescript
import { buildApiUrl } from '@/lib/api-config'

const customUrl = buildApiUrl('v1/custom/endpoint')
```

## Migration from Hardcoded URLs

All files have been updated to use the centralized configuration:

- ✅ `lib/ppt-service.ts` - PowerPoint service
- ✅ `lib/tax-memo-service.ts` - Tax memo service
- ✅ `app/dashboard/modules/company-brain/page.tsx` - Main chat interface

## Environment Variable Format

The `NEXT_PUBLIC_API_URL` should be set to the **base URL** of your backend:

**Correct formats:**
- `http://localhost:8000` ✅
- `https://your-backend.vercel.app` ✅
- `https://api.yourdomain.com` ✅

**Incorrect formats:**
- `http://localhost:8000/api` ❌ (the `/api` is added automatically)
- `http://localhost:8000/` ❌ (no trailing slash)

The system automatically:
1. Removes trailing slashes
2. Adds `/api` prefix where needed
3. Constructs proper endpoint paths

## Troubleshooting

### "Failed to fetch" errors

1. Check that `NEXT_PUBLIC_API_URL` is set correctly
2. Verify the backend is running
3. Check browser console for CORS errors
4. Ensure the URL doesn't have trailing slashes

### Changes not taking effect

1. Restart the Next.js dev server after changing `.env.local`
2. Clear browser cache
3. Check that you're using `NEXT_PUBLIC_` prefix (required for client-side access)

### Production deployment issues

1. Verify environment variables are set in Vercel dashboard
2. Check deployment logs for environment variable values
3. Redeploy after adding/changing environment variables

## Best Practices

1. **Never commit `.env.local`** - It's in `.gitignore` by default
2. **Always use `.env.local.example`** - Keep it updated as a template
3. **Use centralized config** - Import from `lib/api-config.ts` instead of using `process.env` directly
4. **Set all environments in Vercel** - Production, Preview, and Development as needed
5. **Document new endpoints** - Add them to `API_ENDPOINTS` in `lib/api-config.ts`

## Example: Switching Environments

### Development → Staging
```bash
# .env.local
NEXT_PUBLIC_API_URL=https://staging-backend.vercel.app
```

### Staging → Production
```bash
# Set in Vercel dashboard
NEXT_PUBLIC_API_URL=https://production-backend.vercel.app
```

That's it! No code changes needed. 🚀
