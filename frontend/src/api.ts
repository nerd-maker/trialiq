import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

// Create axios instance
const api = axios.create({
    baseURL: API_BASE_URL,
    headers: {
        'Content-Type': 'application/json',
    },
});

// Add token to requests
api.interceptors.request.use((config) => {
    const token = localStorage.getItem('token');
    if (token) {
        config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
});

// Types
export interface RegisterRequest {
    email: string;
    password: string;
    company_name?: string;
}

export interface LoginRequest {
    email: string;
    password: string;
}

export interface AuthResponse {
    access_token: string;
    token_type: string;
    user: {
        id: number;
        email: string;
        company_name?: string;
    };
}

export interface PredictionRequest {
    molecule_smiles?: string;
    indication: string;
    phase: number;
    enrollment: number;
    primary_outcome: string;
    duration_months?: number;
}

export interface SimilarTrial {
    nct_id: string;
    title: string;
    phase: string;
    success: boolean;
    molecule_similarity?: number;
}

export interface RiskFactor {
    type: string;
    severity: string;
    description: string;
}

export interface Recommendation {
    action: string;
    description: string;
    impact: string;
}

export interface PredictionResponse {
    success_probability: number;
    confidence_interval: number[];
    similar_trials: SimilarTrial[];
    risk_factors: RiskFactor[];
    recommendations: Recommendation[];
    model_version: string;
}

// API functions
export const authAPI = {
    register: async (data: RegisterRequest): Promise<AuthResponse> => {
        const response = await api.post('/auth/register', data);
        return response.data;
    },

    login: async (data: LoginRequest): Promise<AuthResponse> => {
        const response = await api.post('/auth/login', data);
        return response.data;
    },

    getCurrentUser: async () => {
        const response = await api.get('/me');
        return response.data;
    },
};

export const predictionAPI = {
    predict: async (data: PredictionRequest): Promise<PredictionResponse> => {
        const response = await api.post('/predict', data);
        return response.data;
    },
};

export default api;
