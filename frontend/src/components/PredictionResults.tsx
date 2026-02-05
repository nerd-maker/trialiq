import { PredictionResponse } from '../api.ts';

interface PredictionResultsProps {
    results: PredictionResponse;
}

export default function PredictionResults({ results }: PredictionResultsProps) {
    const probability = (results.success_probability * 100).toFixed(1);
    const [lower, upper] = results.confidence_interval.map(v => (v * 100).toFixed(1));

    // Determine color based on probability
    const getColorClass = (prob: number) => {
        if (prob >= 0.7) return 'text-green-600 bg-green-50 border-green-200';
        if (prob >= 0.5) return 'text-yellow-600 bg-yellow-50 border-yellow-200';
        return 'text-red-600 bg-red-50 border-red-200';
    };

    const getSeverityColor = (severity: string) => {
        switch (severity.toLowerCase()) {
            case 'high':
                return 'bg-red-100 text-red-800 border-red-200';
            case 'medium':
                return 'bg-yellow-100 text-yellow-800 border-yellow-200';
            case 'low':
                return 'bg-green-100 text-green-800 border-green-200';
            default:
                return 'bg-gray-100 text-gray-800 border-gray-200';
        }
    };

    return (
        <div className="space-y-6">
            {/* Main Prediction */}
            <div className={`bg-white rounded-2xl shadow-lg p-8 border-2 ${getColorClass(results.success_probability)}`}>
                <div className="text-center">
                    <h3 className="text-lg font-medium text-gray-700 mb-2">Predicted Success Probability</h3>
                    <div className="text-6xl font-bold mb-2">{probability}%</div>
                    <p className="text-sm text-gray-600">
                        Confidence Interval: {lower}% - {upper}%
                    </p>
                    <p className="text-xs text-gray-500 mt-2">Model Version: {results.model_version}</p>
                </div>
            </div>

            {/* Risk Factors */}
            {results.risk_factors && results.risk_factors.length > 0 && (
                <div className="bg-white rounded-2xl shadow-lg p-8">
                    <h3 className="text-xl font-bold text-gray-900 mb-4">Risk Factors</h3>
                    <div className="space-y-3">
                        {results.risk_factors.map((risk, index) => (
                            <div
                                key={index}
                                className={`p-4 rounded-lg border ${getSeverityColor(risk.severity)}`}
                            >
                                <div className="flex items-start justify-between">
                                    <div className="flex-1">
                                        <div className="flex items-center gap-2 mb-1">
                                            <span className="font-semibold capitalize">{risk.type.replace(/_/g, ' ')}</span>
                                            <span className={`px-2 py-0.5 rounded text-xs font-medium ${getSeverityColor(risk.severity)}`}>
                                                {risk.severity}
                                            </span>
                                        </div>
                                        <p className="text-sm">{risk.description}</p>
                                    </div>
                                </div>
                            </div>
                        ))}
                    </div>
                </div>
            )}

            {/* Recommendations */}
            {results.recommendations && results.recommendations.length > 0 && (
                <div className="bg-white rounded-2xl shadow-lg p-8">
                    <h3 className="text-xl font-bold text-gray-900 mb-4">Recommendations</h3>
                    <div className="space-y-3">
                        {results.recommendations.map((rec, index) => (
                            <div
                                key={index}
                                className="p-4 rounded-lg bg-blue-50 border border-blue-200"
                            >
                                <div className="flex items-start gap-3">
                                    <div className="flex-shrink-0 mt-1">
                                        <svg className="w-5 h-5 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                                        </svg>
                                    </div>
                                    <div className="flex-1">
                                        <h4 className="font-semibold text-blue-900 mb-1 capitalize">
                                            {rec.action.replace(/_/g, ' ')}
                                        </h4>
                                        <p className="text-sm text-blue-800 mb-1">{rec.description}</p>
                                        <p className="text-xs text-blue-600 font-medium">Impact: {rec.impact}</p>
                                    </div>
                                </div>
                            </div>
                        ))}
                    </div>
                </div>
            )}

            {/* Similar Trials */}
            {results.similar_trials && results.similar_trials.length > 0 && (
                <div className="bg-white rounded-2xl shadow-lg p-8">
                    <h3 className="text-xl font-bold text-gray-900 mb-4">Similar Historical Trials</h3>
                    <div className="overflow-x-auto">
                        <table className="w-full">
                            <thead>
                                <tr className="border-b border-gray-200">
                                    <th className="text-left py-3 px-4 text-sm font-semibold text-gray-700">NCT ID</th>
                                    <th className="text-left py-3 px-4 text-sm font-semibold text-gray-700">Title</th>
                                    <th className="text-left py-3 px-4 text-sm font-semibold text-gray-700">Phase</th>
                                    <th className="text-left py-3 px-4 text-sm font-semibold text-gray-700">Outcome</th>
                                    {results.similar_trials.some(t => t.molecule_similarity) && (
                                        <th className="text-left py-3 px-4 text-sm font-semibold text-gray-700">Similarity</th>
                                    )}
                                </tr>
                            </thead>
                            <tbody>
                                {results.similar_trials.map((trial, index) => (
                                    <tr key={index} className="border-b border-gray-100 hover:bg-gray-50">
                                        <td className="py-3 px-4">
                                            <a
                                                href={`https://clinicaltrials.gov/study/${trial.nct_id}`}
                                                target="_blank"
                                                rel="noopener noreferrer"
                                                className="text-blue-600 hover:text-blue-800 font-mono text-sm"
                                            >
                                                {trial.nct_id}
                                            </a>
                                        </td>
                                        <td className="py-3 px-4 text-sm text-gray-900 max-w-md truncate">
                                            {trial.title}
                                        </td>
                                        <td className="py-3 px-4 text-sm text-gray-600">{trial.phase}</td>
                                        <td className="py-3 px-4">
                                            <span
                                                className={`px-2 py-1 rounded text-xs font-medium ${trial.success
                                                    ? 'bg-green-100 text-green-800'
                                                    : 'bg-red-100 text-red-800'
                                                    }`}
                                            >
                                                {trial.success ? 'Success' : 'Failed'}
                                            </span>
                                        </td>
                                        {trial.molecule_similarity !== undefined && (
                                            <td className="py-3 px-4 text-sm text-gray-600">
                                                {(trial.molecule_similarity * 100).toFixed(0)}%
                                            </td>
                                        )}
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                </div>
            )}
        </div>
    );
}
