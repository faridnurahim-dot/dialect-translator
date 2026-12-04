# Frontend (not started yet)

Waiting for the design. When ready, one person creates the React app here (on a new branch):

```
cd frontend
npm create vite@latest . -- --template react
npm install
npm run dev
```

If Vite asks about the folder not being empty, choose to **ignore files and continue** (keep this README).

The site opens at http://localhost:5173. It calls the backend with:

```js
fetch("http://localhost:8000/api/translate", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ text, direction: "kel_to_std" }),
});
```

See `PROJECT_CONTEXT.md` in the main folder for the full API contract.
