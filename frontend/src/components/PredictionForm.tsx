import { useState } from 'react';
import toast from 'react-hot-toast';
import { predictionAPI, PredictionRequest, PredictionResponse } from '../api.ts';
import PredictionResults from './PredictionResults.tsx';

const COMMON_CONDITIONS = [
    'Type 2 Diabetes',
    'Hypertension',
    'Breast Cancer',
    'Lung Cancer',
    'Alzheimer\'s Disease',
    'Rheumatoid Arthritis',
    'Heart Failure',
    'Depression',
    'Obesity',
    'Asthma',
];

export default function PredictionForm() {
    const [isLoading, setIsLoading] = useState(false);
    const [results, setResults] = useState<PredictionResponse | null>(null);
    const [formData, setFormData] = useState<PredictionRequest>({
        indication: '',
        phase: 2,
        enrollment: 100,
        primary_outcome: '',
        duration_months: 6,
        molecule_smiles: '',
    });

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();

        // Validation
        if (!formData.indication || !formData.primary_outcome) {
            toast.error('Please fill in all required fields');
            return;
        }

        if (formData.enrollment <= 0) {
            toast.error('Enrollment must be greater than 0');
            return;
        }

        setIsLoading(true);
        setResults(null);

        try {
            const requestData: PredictionRequest = {
                indication: formData.indication,
                phase: formData.phase,
                enrollment: formData.enrollment,
                primary_outcome: formData.primary_outcome,
            };

            if (formData.duration_months && formData.duration_months > 0) {
                requestData.duration_months = formData.duration_months;
            }

            if (formData.molecule_smiles && formData.molecule_smiles.trim()) {
                requestData.molecule_smiles = formData.molecule_smiles.trim();
            }

            const response = await predictionAPI.predict(requestData);
            setResults(response);
            toast.success('Prediction generated successfully!');
        } catch (error: any) {
            const message = error.response?.data?.detail || 'Prediction failed';
            toast.error(message);
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <div className="space-y-8">
            {/* Input Form */}
            <div className="bg-white rounded-2xl shadow-lg p-8">
                <div className="mb-6">
                    <h2 className="text-2xl font-bold text-gray-900">Trial Parameters</h2>
                    <p className="text-gray-600 mt-1">Enter your clinical trial details to predict success probability</p>
                </div>

                <form onSubmit={handleSubmit} className="space-y-6">
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                        {/* Indication */}
                        <div>
                            <label htmlFor="indication" className="block text-sm font-medium text-gray-700 mb-2">
                                Indication <span className="text-red-500">*</span>
                            </label>
                            <select
                                id="indication"
                                required
                                value={formData.indication}
                                onChange={(e) => setFormData({ ...formData, indication: e.target.value })}
                                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition-all"
                            >
                                <option value="">Select condition...</option>
                                {COMMON_CONDITIONS.map((condition) => (
                                    <option key={condition} value={condition}>
                                        {condition}
                                    </option>
                                ))}
                                <option value="other">Other (type below)</option>
                            </select>
                            {formData.indication === 'other' && (
                                <input
                                    type="text"
                                    placeholder="Enter condition name"
                                    className="w-full mt-2 px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none"
                                    onChange={(e) => setFormData({ ...formData, indication: e.target.value })}
                                />
                            )}
                        </div>

                        {/* Phase */}
                        <div>
                            <label htmlFor="phase" className="block text-sm font-medium text-gray-700 mb-2">
                                Phase <span className="text-red-500">*</span>
                            </label>
                            <select
                                id="phase"
                                required
                                value={formData.phase}
                                onChange={(e) => setFormData({ ...formData, phase: parseInt(e.target.value) })}
                                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition-all"
                            >
                                <option value={1}>Phase 1</option>
                                <option value={2}>Phase 2</option>
                                <option value={3}>Phase 3</option>
                            </select>
                        </div>

                        {/* Enrollment */}
                        <div>
                            <label htmlFor="enrollment" className="block text-sm font-medium text-gray-700 mb-2">
                                Enrollment (Patients) <span className="text-red-500">*</span>
                            </label>
                            <input
                                id="enrollment"
                                type="number"
                                required
                                min="1"
                                value={formData.enrollment}
                                onChange={(e) => setFormData({ ...formData, enrollment: parseInt(e.target.value) })}
                                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition-all"
                                placeholder="e.g., 240"
                            />
                        </div>

                        {/* Duration */}
                        <div>
                            <label htmlFor="duration" className="block text-sm font-medium text-gray-700 mb-2">
                                Duration (Months)
                            </label>
                            <input
                                id="duration"
                                type="number"
                                min="1"
                                value={formData.duration_months || ''}
                                onChange={(e) => setFormData({ ...formData, duration_months: parseInt(e.target.value) || undefined })}
                                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition-all"
                                placeholder="e.g., 6"
                            />
                        </div>
                    </div>

                    {/* Primary Outcome */}
                    <div>
                        <label htmlFor="outcome" className="block text-sm font-medium text-gray-700 mb-2">
                            Primary Outcome <span className="text-red-500">*</span>
                        </label>
                        <input
                            id="outcome"
                            type="text"
                            required
                            value={formData.primary_outcome}
                            onChange={(e) => setFormData({ ...formData, primary_outcome: e.target.value })}
                            className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition-all"
                            placeholder="e.g., HbA1c reduction ≥0.5%"
                        />
                    </div>

                    {/* Molecule SMILES (Optional) */}
                    <div>
                        <label htmlFor="smiles" className="block text-sm font-medium text-gray-700 mb-2">
                            Molecule SMILES (Optional)
                        </label>
                        <input
                            id="smiles"
                            type="text"
                            value={formData.molecule_smiles}
                            onChange={(e) => setFormData({ ...formData, molecule_smiles: e.target.value })}
                            className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition-all font-mono text-sm"
                            placeholder="e.g., CN(C)C(=N)NC(=N)N"
                        />
                        <p className="text-xs text-gray-500 mt-1">
                            Providing SMILES enables molecule similarity analysis
                        </p>
                    </div>

                    {/* Submit Button */}
                    <button
                        type="submit"
                        disabled={isLoading}
                        className="w-full bg-blue-600 text-white py-3 rounded-lg font-medium hover:bg-blue-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center"
                    >
                        {isLoading ? (
                            <>
                                <svg className="animate-spin -ml-1 mr-3 h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                                </svg>
                                Analyzing Trial...
                            </>
                        ) : (
                            'Predict Success Probability'
                        )}
                    </button>
                </form>
            </div>

            {/* Results */}
            {results && <PredictionResults results={results} />}
        </div>
    );
}
