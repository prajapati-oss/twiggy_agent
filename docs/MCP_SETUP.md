# Twiggy Genie — Remote MCP Server Setup

The Twiggy MCP Server is exposed via **Streamable HTTP** at `/mcp` using the official Python MCP SDK (`mcp.server.mcpserver.MCPServer`).

## 1. Obtain a Bearer Token

### Option A: Automated Evaluation Token
```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{
    "diet": "veg",
    "allergens": ["peanuts"],
    "city": "Bangalore",
    "budget": 500
  }'
```
Response:
```json
{"token": "<your-bearer-token>"}
```

### Option B: Standard User Login
Use `POST /api/auth/register` or `POST /api/auth/login` to obtain `access_token`.

## 2. Connect with MCP Inspector

1. Start the backend server:
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
2. Launch MCP Inspector:
   ```bash
   npx @modelcontextprotocol/inspector
   ```
3. In MCP Inspector:
   - **Transport Type**: `Streamable HTTP`
   - **URL**: `http://localhost:8000/mcp/`
   - **Authentication / Headers**:
     `Authorization: Bearer <your-bearer-token>`
4. Click **Connect** and inspect/invoke all 8 tools:
   - `search_restaurants`
   - `get_menu`
   - `add_to_cart`
   - `view_cart`
   - `preview_order`
   - `place_order`
   - `track_order`
   - `cancel_order`

## 3. Connect from Cursor / Claude Desktop (Remote HTTP)

```json
{
  "mcpServers": {
    "twiggy-genie": {
      "url": "http://localhost:8000/mcp/",
      "headers": {
        "Authorization": "Bearer <your-bearer-token>"
      }
    }
  }
}
```
