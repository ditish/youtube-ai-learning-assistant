import { useEffect, useState } from "react";
import { puter } from "@heyputer/puter.js";


import AuthSection from "./components/AuthSection";
import ModelSelector from "./components/ModelSelector";
import UsagePanel from "./components/UsagePanel";
import VideoLoader from "./components/VideoLoader";
import PdfGenerator from "./components/PdfGenerator";
import ChatMessages from "./components/ChatMessages";
import ChatInput from "./components/ChatInput";

import { extractAnswer } from "./utils/ai";
import {
  createAnswerPrompt,
  createPdfBatchPrompt,
  createFinalPdfPrompt,
  createRelevantMomentsPrompt,
  createMomentVerificationPrompt,
  createQueryRewritePrompt
} from "./prompts/prompts";

const API = "http://localhost:8000";

export default function App() {
  const [puterUser, setPuterUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);

  const [availableModels, setAvailableModels] = useState([]);
  const [selectedModel, setSelectedModel] = useState("");
  const [modelsLoading, setModelsLoading] = useState(false);
  const [modelsError, setModelsError] = useState("");

  const [puterUsage, setPuterUsage] = useState(null);
  const [usageLoading, setUsageLoading] = useState(false);
  const [usageError, setUsageError] = useState("");

  const [video, setVideo] = useState("");
  const [videoId, setVideoId] = useState(null);
  const [loading, setLoading] = useState(false);

  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [asking, setAsking] = useState(false);

  const [error, setError] = useState("");

  const [generatingPdf, setGeneratingPdf] = useState(false);
  const [pdfProgress, setPdfProgress] = useState(0);
  const [pdfStage, setPdfStage] = useState("");
  const [pdfProvider, setPdfProvider] = useState("");
  const [generatingRewrites, setGeneratingRewrites] = useState(false);

  async function generateRewrittenQueries(event) {
  const file = event.target.files?.[0];

  if (!file) return;

  if (!selectedModel) {
    alert("Please select a Puter model first.");
    event.target.value = "";
    return;
  }

  try {
    setGeneratingRewrites(true);

    const groundTruth = JSON.parse(await file.text());

    const questions = groundTruth.videos.flatMap(video =>
      video.questions.map(item => ({
        question_id: item.id,
        language: video.language,
        video_id: video.video_id,
        original_question: item.question,
        relevant_chunk_ids: item.relevant_chunk_ids
      }))
    );

    const rewrittenQuestions = [];

    for (let i = 0; i < questions.length; i++) {
      const item = questions[i];

      console.log(
        `Rewriting ${i + 1}/${questions.length}: ${item.question_id}`
      );

      const prompt = createQueryRewritePrompt(item.original_question);

      const response = await puter.ai.chat(prompt, {
        model: selectedModel,
        normalize: true,
      });

      const rewrittenQuery = extractAnswer(response).trim();

      if (!rewrittenQuery) {
        throw new Error(`Empty rewrite for ${item.question_id}`);
      }

      rewrittenQuestions.push({
        ...item,
        rewritten_query: rewrittenQuery
      });
    }

    const output = {
      experiment: "Rewritten Query Evaluation",
      model: selectedModel,
      total_questions: rewrittenQuestions.length,
      questions: rewrittenQuestions
    };

    const blob = new Blob(
      [JSON.stringify(output, null, 4)],
      { type: "application/json" }
    );

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = "rewritten_queries.json";
    link.click();

    URL.revokeObjectURL(url);

    alert("All 12 rewritten queries generated successfully.");

  } catch (error) {
    console.error("Query rewriting evaluation failed:", error);
    alert(error.message || "Failed to generate rewritten queries.");
  } finally {
    setGeneratingRewrites(false);
    event.target.value = "";
  }
}

  useEffect(() => {
    const checkPuterLogin = async () => {
      try {
        if (puter.auth.isSignedIn()) {
          const user = await puter.auth.getUser();
          setPuterUser(user);
        }
      } catch (error) {
        console.error("Puter authentication check failed:", error);
      } finally {
        setAuthLoading(false);
      }
    };
    checkPuterLogin();
  }, []);

  const handlePuterLogin = async () => {
    try {
      setError("");
      await puter.auth.signIn();
      const user = await puter.auth.getUser();
      setPuterUser(user);
    } catch (error) {
      console.error("Puter login failed:", error);
      setError(
        error?.error === "auth_window_closed"
          ? "Login was cancelled. Please try signing in again."
          : error?.msg || "Puter login failed. Please try again."
      );
    }
  };

  const loadPuterUsage = async () => {
    setUsageLoading(true);
    setUsageError("");
    try {
      const result = await puter.auth.getMonthlyUsage();
      setPuterUsage(result);
    } catch (error) {
      console.error("Failed to load Puter usage:", error);
      setUsageError(error?.msg || "Could not load AI usage.");
    } finally {
      setUsageLoading(false);
    }
  };

  useEffect(() => {
    if (!puterUser) {
      setAvailableModels([]);
      setSelectedModel("");
      return;
    }

    const loadModels = async () => {
      setModelsLoading(true);
      setModelsError("");
      try {
        const models = await puter.ai.listModels();
        if (!Array.isArray(models) || models.length === 0) {
          throw new Error("No AI models are currently available.");
        }
        setAvailableModels(models);
        const preferredModel =
          models.find((model) => model.id?.includes("deepseek-v4.1-flash")) ||
          models.find((model) => model.id?.includes("gpt-5.4-nano")) ||
          models[0];
        setSelectedModel(preferredModel.puterId || preferredModel.id);
      } catch (error) {
        console.error("Failed to load Puter models:", error);
        setModelsError(error.message || "Could not load AI models.");
      } finally {
        setModelsLoading(false);
      }
    };
    loadModels();
  }, [puterUser]);

  useEffect(() => {
    if (puterUser) {
      loadPuterUsage();
    } else {
      setPuterUsage(null);
    }
  }, [puterUser]);

  const handlePuterLogout = async () => {
    try {
      await puter.auth.signOut();
      setPuterUser(null);
    } catch (error) {
      console.error("Puter logout failed:", error);
      setError("Could not sign out.");
    }
  };

  const loadVideo = async () => {
    if (!video.trim()) return;
    setLoading(true);
    setError("");
    setMessages([]);
    setVideoId(null);
    try {
      const res = await fetch(`${API}/load`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ video }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to load video.");
      setVideoId(data.video_id);
    } catch (error) {
      setError(error.message);
    } finally {
      setLoading(false);
    }
  };

 

const ask = async (suggestedQuestion) => {
  const q = (
    typeof suggestedQuestion === "string" ? suggestedQuestion : question
  ).trim();

  if (!q || !videoId || asking) return;

  if (!puterUser) {
    setError("Please sign in with Puter before asking questions.");
    return;
  }

  if (!selectedModel) {
    setError("Please select an AI model.");
    return;
  }

  setError("");
  setMessages((current) => [...current, { role: "user", text: q }]);
  setQuestion("");
  setAsking(true);

  
try {
    // 1. Rewrite the user's question for better retrieval.
    let searchQuery = q;

    try {
      const rewritePrompt = createQueryRewritePrompt(q);

      const rewriteResponse = await puter.ai.chat(rewritePrompt, {
        model: selectedModel,
        normalize: true,
      });

      const rewrittenQuery = extractAnswer(rewriteResponse).trim();

      if (rewrittenQuery) {
        searchQuery = rewrittenQuery;
      }

      console.log("Original question:", q);
      console.log("Rewritten search query:", searchQuery);

    } catch (rewriteError) {
      console.warn(
        "Query rewriting failed. Using original question:",
        rewriteError
      );
    }

    // 2. Retrieve the six reranked passages.
    const res = await fetch(`${API}/retrieve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        video_id: videoId,
        question: q,
        search_query: searchQuery,
      }),
    });


    const data = await res.json();

    if (!res.ok) {
      throw new Error(data.detail || "Transcript retrieval failed.");
    }

    // 2. Generate the answer.
    const promptText = createAnswerPrompt({
      metadataContext: data.metadata_context,
      transcript: data.context,
      question: q,
    });

    const response = await puter.ai.chat(promptText, {
      model: selectedModel,
      normalize: true,
    });

    const answer = extractAnswer(response);

    // 3. Select and verify relevant moments separately.
    let relevantMoments = [];

    try {
      if (Array.isArray(data.passages) && data.passages.length > 0) {

        // Select relevant moments.
        const momentPrompt = createRelevantMomentsPrompt({
          question: q,
          answer,
          passages: data.passages.map((passage) => ({
            id: passage.id,
            text: passage.text,
          })),
        });

        const momentResponse = await puter.ai.chat(momentPrompt, {
          model: selectedModel,
          normalize: true,
        });

        const selectedMoments = parseRelevantMoments(momentResponse);

        // Verify selected moments.
        let verifiedMoments = [];

        if (selectedMoments.length > 0) {
          const verificationPrompt = createMomentVerificationPrompt({
            question: q,
            answer,
            passages: data.passages.map((passage) => ({
              id: passage.id,
              text: passage.text,
            })),
            selectedMoments,
          });

          const verificationResponse = await puter.ai.chat(
            verificationPrompt,
            {
              model: selectedModel,
              normalize: true,
            }
          );

          verifiedMoments = parseRelevantMoments(verificationResponse);
        }

        // 4. Validate verified moments with the backend.
        if (verifiedMoments.length > 0) {
          const validationRes = await fetch(`${API}/validate-moments`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              video_id: videoId,
              retrieval_id: data.retrieval_id,
              moments: verifiedMoments,
            }),
          });

          const validationData = await validationRes.json();

          if (!validationRes.ok) {
            throw new Error(
              validationData.detail || "Moment validation failed."
            );
          }

          relevantMoments = validationData.moments || [];
        }
      }
    } catch (momentError) {
      // Moment generation must not prevent the answer from being displayed.
      console.error("Relevant moment generation error:", momentError);
    }

    // 5. Store the answer and validated moments together.
    setMessages((current) => [
      ...current,
      {
        role: "bot",
        text: answer,
        followUpQuestions: [],
        relevantMoments,
      },
    ]);

  } catch (error) {
    console.error("Question answering error:", error);

    setMessages((current) => [
      ...current,
      {
        role: "bot",
        text: `Error: ${error.message}`,
        followUpQuestions: [],
        relevantMoments: [],
      },
    ]);
  } finally {
    setAsking(false);
  }
};



  const generatePDF = async () => {
    if (!videoId || generatingPdf) return;
    if (!puterUser) {
      setError("Please sign in with Puter before generating a PDF.");
      return;
    }
    if (!selectedModel) {
      setError("Please select an AI model.");
      return;
    }

    setGeneratingPdf(true);
    setPdfProgress(0);
    setPdfStage("Fetching video transcript");
    setPdfProvider(selectedModel);
    setError("");

    try {
      const contextRes = await fetch(`${API}/pdf-context/${videoId}`);
      if (!contextRes.ok) {
        const data = await contextRes.json();
        throw new Error(data.detail || "Could not fetch video transcript.");
      }

      const contextData = await contextRes.json();
      const chunks = contextData.chunks || [];
      const metadata = contextData.metadata || {};
      if (chunks.length === 0) {
        throw new Error("No transcript chunks are available.");
      }

      const batchSize = 4;
      const batchNotes = [];
      const totalBatches = Math.ceil(chunks.length / batchSize);

      for (let start = 0; start < chunks.length; start += batchSize) {
        const batch = chunks.slice(start, start + batchSize);
        const batchNumber = Math.floor(start / batchSize) + 1;
        setPdfStage(
          `Generating study notes (${batchNumber}/${totalBatches})`
        );

        const batchPrompt = createPdfBatchPrompt(batch.join("\n\n"));
        const response = await puter.ai.chat(batchPrompt, {
          model: selectedModel,
          normalize: true,
        });
        batchNotes.push(
          `SECTION ${batchNumber}\n${extractAnswer(response)}`
        );

        setPdfProgress(
          10 + Math.round((batchNumber / totalBatches) * 70)
        );
      }

      setPdfStage("Organizing final study notes");
      const finalPrompt = createFinalPdfPrompt({
        title: metadata.title,
        channel: metadata.channel,
        batchNotes: batchNotes.join("\n\n"),
      });

      const finalResponse = await puter.ai.chat(finalPrompt, {
        model: selectedModel,
        normalize: true,
      });
      const notes = extractAnswer(finalResponse);

      setPdfProgress(90);
      setPdfStage("Creating PDF document");

      const pdfRes = await fetch(`${API}/generate-pdf`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ video_id: videoId, notes }),
      });

      if (!pdfRes.ok) {
        let errorMessage = "PDF creation failed.";
        try {
          const data = await pdfRes.json();
          errorMessage = data.detail || errorMessage;
        } catch {
          // Keep the default message if the response is not JSON.
        }
        throw new Error(errorMessage);
      }

      const blob = await pdfRes.blob();
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `youtube_study_notes_${videoId}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);

      setPdfProgress(100);
      setPdfStage("PDF generation completed");
      alert(`Study notes PDF generated using ${selectedModel}.`);
    } catch (error) {
      console.error("PDF generation error:", error);
      setPdfStage("PDF generation failed");
      setError(error.message || "PDF generation failed.");
    } finally {
      setGeneratingPdf(false);
    }
  };
  
function parseRelevantMoments(response) {
  try {
    const raw = extractAnswer(response)
      .trim()
      .replace(/^```(?:json)?\s*/i, "")
      .replace(/\s*```$/, "");

    const parsed = JSON.parse(raw);

    if (!Array.isArray(parsed.moments)) {
      return [];
    }

    return parsed.moments
      .filter(
        (moment) =>
          Number.isInteger(moment.id) &&
          typeof moment.title === "string" &&
          typeof moment.description === "string" &&
          moment.title.trim() &&
          moment.description.trim()
      )
      .slice(0, 3);

  } catch (error) {
    console.error("Failed to parse relevant moments:", error);
    return [];
  }
}


  return (
    <div
      style={{
        maxWidth: 760,
        margin: "40px auto",
        fontFamily: "sans-serif",
        padding: 16,
      }}
    >
      <h2>YouTube Learning Assistant</h2>
      <div
  style={{
    margin: "20px 0",
    padding: 16,
    border: "1px solid #ccc",
    borderRadius: 8,
  }}
>
  <h3>Retrieval Evaluation</h3>

  <p>
    Generate rewritten queries for the 12-question evaluation dataset.
  </p>

  <input
    type="file"
    accept=".json"
    onChange={generateRewrittenQueries}
    disabled={generatingRewrites}
  />

  {generatingRewrites && (
    <p>Generating rewritten queries. Please wait...</p>
  )}
</div>

      <AuthSection
        user={puterUser}
        loading={authLoading}
        onLogin={handlePuterLogin}
        onLogout={handlePuterLogout}
      />

      <ModelSelector
        user={puterUser}
        models={availableModels}
        selectedModel={selectedModel}
        onModelChange={setSelectedModel}
        loading={modelsLoading}
        error={modelsError}
        asking={asking}
      />

      <UsagePanel
        user={puterUser}
        usage={puterUsage}
        loading={usageLoading}
        error={usageError}
        onRefresh={loadPuterUsage}
      />

      <VideoLoader
        video={video}
        setVideo={setVideo}
        onLoad={loadVideo}
        loading={loading}
      />

      {error && <p style={{ color: "crimson" }}>{error}</p>}

      <PdfGenerator
        videoId={videoId}
        generating={generatingPdf}
        progress={pdfProgress}
        stage={pdfStage}
        provider={pdfProvider}
        onGenerate={generatePDF}
      />

      <ChatMessages
        messages={messages}
        videoId={videoId}
        asking={asking}
        onFollowUp={ask}
      />

      <ChatInput
        videoId={videoId}
        question={question}
        setQuestion={setQuestion}
        onAsk={ask}
        asking={asking}
      />
    </div>
  );
}



