import { useState } from "react";
import { motion } from "framer-motion";
import Sidebar from "../components/Sidebar";
import { Brain, Zap, Shield, Target } from "lucide-react";
import { toast } from "sonner";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;

const Intelligence = ({ user, logout, token }) => {
  const [text, setText] = useState("");
  const [analysisType, setAnalysisType] = useState("general");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  const analysisTypes = [
    { id: "general", label: "General Analysis", icon: Brain },
    { id: "bias", label: "Bias Detection", icon: Shield },
    { id: "intent", label: "Intent Detection", icon: Target },
    { id: "reasoning", label: "Reasoning Analysis", icon: Zap },
  ];

  const runAnalysis = async () => {
    if (!text.trim()) {
      toast.error("Please enter text to analyze");
      return;
    }

    setLoading(true);
    try {
      const response = await fetch(`${BACKEND_URL}/api/intelligence/analyze`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ text, analysis_type: analysisType }),
      });

      if (response.ok) {
        const data = await response.json();
        setResult(data);
        toast.success("Analysis complete");
      } else {
        toast.error("Analysis failed");
      }
    } catch (error) {
      toast.error("Connection error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen bg-void text-white">
      <Sidebar user={user} logout={logout} />

      <div className="flex-1 p-8">
        <motion.div initial={{ y: 20, opacity: 0 }} animate={{ y: 0, opacity: 1 }}>
          <div className="mb-12">
            <h1 className="heading-font text-5xl mb-2">INTELLIGENCE ANALYSIS</h1>
            <p className="body-font text-gray-400">
              Advanced AI reasoning and cognitive analysis
            </p>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
            <div className="space-y-6">
              <div className="glass-heavy rounded-2xl p-8">
                <h2 className="heading-font text-2xl mb-6">INPUT</h2>
                <div className="space-y-4">
                  <div>
                    <label className="label-font block mb-2">TEXT TO ANALYZE</label>
                    <textarea
                      value={text}
                      onChange={(e) => setText(e.target.value)}
                      data-testid="intelligence-input"
                      className="w-full px-4 py-3 bg-black/50 border border-white/10 rounded-xl text-white placeholder:text-gray-600 focus:border-neon-cyan focus:outline-none h-48 resize-none"
                      placeholder="Enter text for AI analysis..."
                    />
                  </div>

                  <div>
                    <label className="label-font block mb-3">ANALYSIS TYPE</label>
                    <div className="grid grid-cols-2 gap-3">
                      {analysisTypes.map((type) => {
                        const Icon = type.icon;
                        return (
                          <button
                            key={type.id}
                            onClick={() => setAnalysisType(type.id)}
                            data-testid={`analysis-type-${type.id}`}
                            className={`p-4 rounded-xl transition-all ${
                              analysisType === type.id
                                ? "bg-neon-purple border-2 border-neon-purple"
                                : "glass-light border border-white/10 hover:border-neon-cyan/50"
                            }`}
                          >
                            <Icon className="w-6 h-6 mb-2" />
                            <span className="body-font text-sm">{type.label}</span>
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <button
                    onClick={runAnalysis}
                    disabled={loading}
                    data-testid="run-analysis-button"
                    className="w-full py-4 bg-neon-purple hover:bg-neon-cyan text-white heading-font text-sm tracking-widest rounded-xl transition-colors neon-glow disabled:opacity-50"
                  >
                    {loading ? "ANALYZING..." : "RUN ANALYSIS"}
                  </button>
                </div>
              </div>
            </div>

            <div className="glass-heavy rounded-2xl p-8">
              <h2 className="heading-font text-2xl mb-6">RESULTS</h2>
              {result ? (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="space-y-4"
                  data-testid="intelligence-result"
                >
                  <div className="glass-light rounded-xl p-4">
                    <div className="label-font mb-2 text-neon-cyan">
                      ANALYSIS TYPE: {result.type.toUpperCase()}
                    </div>
                    <div className="body-font text-gray-300 whitespace-pre-wrap">
                      {result.analysis}
                    </div>
                  </div>
                </motion.div>
              ) : (
                <div className="flex flex-col items-center justify-center h-96 text-center">
                  <Brain className="w-20 h-20 text-gray-700 mb-4" />
                  <p className="body-font text-gray-500">
                    Enter text and run analysis to see results
                  </p>
                </div>
              )}
            </div>
          </div>

          <div className="mt-8 grid grid-cols-1 md:grid-cols-3 gap-6">
            <motion.div
              whileHover={{ scale: 1.02 }}
              className="glass-heavy rounded-2xl p-6"
            >
              <Shield className="w-10 h-10 text-neon-purple mb-4" />
              <h3 className="heading-font text-lg mb-2">BIAS DETECTION</h3>
              <p className="body-font text-sm text-gray-400">
                Identifies cognitive biases including confirmation, anchoring, and availability
                biases
              </p>
            </motion.div>

            <motion.div
              whileHover={{ scale: 1.02 }}
              className="glass-heavy rounded-2xl p-6"
            >
              <Target className="w-10 h-10 text-neon-cyan mb-4" />
              <h3 className="heading-font text-lg mb-2">INTENT DETECTION</h3>
              <p className="body-font text-sm text-gray-400">
                Analyzes user input to detect intent with confidence scoring
              </p>
            </motion.div>

            <motion.div
              whileHover={{ scale: 1.02 }}
              className="glass-heavy rounded-2xl p-6"
            >
              <Zap className="w-10 h-10 text-neon-pink mb-4" />
              <h3 className="heading-font text-lg mb-2">REASONING TRANSPARENCY</h3>
              <p className="body-font text-sm text-gray-400">
                Explains why conclusions were reached and identifies logical patterns
              </p>
            </motion.div>
          </div>
        </motion.div>
      </div>
    </div>
  );
};

export default Intelligence;