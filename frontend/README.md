# Frontend README

## Development

Start the development server:
```bash
npm run dev
```

The app will be available at `http://localhost:3000`

## Build for Production

```bash
npm run build
```

## Environment Variables

Copy `.env.example` to `.env` and configure:
- `VITE_API_URL` - Backend API URL (default: http://localhost:8000)

## Features

- ✅ User authentication (register/login)
- ✅ JWT token management
- ✅ Clinical trial prediction form
- ✅ Results visualization
- ✅ Risk factor analysis
- ✅ Recommendations display
- ✅ Similar trials table
- ✅ Responsive design
- ✅ Loading states
- ✅ Error handling

## Tech Stack

- React 18
- TypeScript
- Vite
- TailwindCSS
- Axios
- React Hot Toast

## Project Structure

```
src/
├── components/
│   ├── Login.tsx           # Authentication UI
│   ├── PredictionForm.tsx  # Trial input form
│   └── PredictionResults.tsx # Results display
├── api.ts                  # API client
├── App.tsx                 # Main app component
├── main.tsx                # Entry point
└── index.css               # Global styles
```
