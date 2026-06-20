import { useEffect, useMemo, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View
} from "react-native";

type CreativeBrief = {
  title: string;
  goal: string;
  audience: string;
  mood: string;
  visual_style: string;
  aspect_ratio: string;
  duration_seconds: number;
  negative_prompt: string;
};

type StoryboardScene = {
  id: string;
  order: number;
  duration_seconds: number;
  visual_prompt: string;
  camera: string;
  text_overlay: string;
  narration: string;
};

type RenderJob = {
  id: string;
  project_id: string;
  scene_id: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  output_path?: string | null;
  error?: string | null;
};

const API_URL = process.env.EXPO_PUBLIC_LOCAL_API_URL ?? "http://127.0.0.1:8787";

export default function StudioScreen() {
  const [idea, setIdea] = useState("A cozy coffee shop launch video for Instagram Reels");
  const [questions, setQuestions] = useState<string[]>([]);
  const [brief, setBrief] = useState<CreativeBrief | null>(null);
  const [scenes, setScenes] = useState<StoryboardScene[]>([]);
  const [projectId, setProjectId] = useState<string | null>(null);
  const [jobs, setJobs] = useState<RenderJob[]>([]);
  const [capabilities, setCapabilities] = useState<Record<string, unknown> | null>(null);
  const [busy, setBusy] = useState(false);

  const canStoryboard = Boolean(brief);
  const canRender = scenes.length > 0 && Boolean(projectId);

  useEffect(() => {
    fetchJson<Record<string, unknown>>("/capabilities").then(setCapabilities).catch(() => setCapabilities(null));
  }, []);

  useEffect(() => {
    if (jobs.length === 0) return;
    const timer = setInterval(async () => {
      const refreshed = await Promise.all(
        jobs.map((job) => fetchJson<RenderJob>(`/render/jobs/${job.id}`).catch(() => job))
      );
      setJobs(refreshed);
    }, 1500);
    return () => clearInterval(timer);
  }, [jobs]);

  const statusText = useMemo(() => {
    if (!capabilities) return "Local API not connected";
    const executor = capabilities.executor as { mode?: string; ffmpeg?: boolean; ltx_video_ready?: boolean };
    return `Executor: ${executor?.mode ?? "unknown"} · FFmpeg: ${executor?.ffmpeg ? "ready" : "missing"} · LTX: ${
      executor?.ltx_video_ready ? "ready" : "not configured"
    }`;
  }, [capabilities]);

  async function generateBrief() {
    setBusy(true);
    try {
      const project = await fetchJson<{ id: string }>("/projects", {
        method: "POST",
        body: JSON.stringify({
          idea,
          platform: "shorts",
          aspect_ratio: "9:16",
          duration_seconds: 3
        })
      });
      setProjectId(project.id);
      const clarify = await fetchJson<{ questions: string[] }>("/assistant/clarify", {
        method: "POST",
        body: JSON.stringify({ idea, platform: "shorts", aspect_ratio: "9:16", duration_seconds: 3 })
      });
      setQuestions(clarify.questions);
      const nextBrief = await fetchJson<CreativeBrief>("/assistant/brief", {
        method: "POST",
        body: JSON.stringify({ idea, platform: "shorts", aspect_ratio: "9:16", duration_seconds: 3 })
      });
      setBrief(nextBrief);
      await fetchJson(`/projects/${project.id}/brief`, {
        method: "POST",
        body: JSON.stringify(nextBrief)
      });
    } catch (error) {
      showError(error);
    } finally {
      setBusy(false);
    }
  }

  async function generateStoryboard() {
    if (!brief || !projectId) return;
    setBusy(true);
    try {
      const storyboard = await fetchJson<{ scenes: StoryboardScene[] }>("/assistant/storyboard", {
        method: "POST",
        body: JSON.stringify(brief)
      });
      setScenes(storyboard.scenes);
      await fetchJson(`/projects/${projectId}/storyboard`, {
        method: "POST",
        body: JSON.stringify(storyboard)
      });
    } catch (error) {
      showError(error);
    } finally {
      setBusy(false);
    }
  }

  async function renderFirstScene() {
    if (!projectId || scenes.length === 0) return;
    setBusy(true);
    try {
      const job = await fetchJson<RenderJob>("/render/scene", {
        method: "POST",
        body: JSON.stringify({
          project_id: projectId,
          scene: scenes[0],
          settings: {
            mode: "fast_preview",
            width: 576,
            duration_seconds: 3,
            model: "ltxv-2b-0.9.8-distilled"
          }
        })
      });
      setJobs((current) => [job, ...current]);
    } catch (error) {
      showError(error);
    } finally {
      setBusy(false);
    }
  }

  return (
    <ScrollView contentContainerStyle={styles.page}>
      <View style={styles.header}>
        <Text style={styles.kicker}>Local-first studio</Text>
        <Text style={styles.title}>AI Video Maker</Text>
        <Text style={styles.subtitle}>{statusText}</Text>
      </View>

      <View style={styles.panel}>
        <Text style={styles.label}>Rough idea</Text>
        <TextInput
          multiline
          value={idea}
          onChangeText={setIdea}
          style={styles.input}
          placeholder="Describe the video you want to create"
        />
        <Pressable style={[styles.button, busy && styles.buttonDisabled]} disabled={busy} onPress={generateBrief}>
          {busy ? <ActivityIndicator color="#ffffff" /> : <Text style={styles.buttonText}>Clarify Idea</Text>}
        </Pressable>
      </View>

      {questions.length > 0 && (
        <View style={styles.panel}>
          <Text style={styles.sectionTitle}>Clarifying questions</Text>
          {questions.map((question) => (
            <Text key={question} style={styles.listItem}>
              {question}
            </Text>
          ))}
        </View>
      )}

      {brief && (
        <View style={styles.panel}>
          <Text style={styles.sectionTitle}>{brief.title}</Text>
          <Text style={styles.body}>{brief.goal}</Text>
          <Text style={styles.meta}>Audience: {brief.audience}</Text>
          <Text style={styles.meta}>Style: {brief.visual_style}</Text>
          <Text style={styles.meta}>Mood: {brief.mood}</Text>
          <Pressable
            style={[styles.secondaryButton, (!canStoryboard || busy) && styles.buttonDisabled]}
            disabled={!canStoryboard || busy}
            onPress={generateStoryboard}
          >
            <Text style={styles.secondaryButtonText}>Create Storyboard</Text>
          </Pressable>
        </View>
      )}

      {scenes.length > 0 && (
        <View style={styles.panel}>
          <View style={styles.row}>
            <Text style={styles.sectionTitle}>Storyboard</Text>
            <Pressable
              style={[styles.smallButton, (!canRender || busy) && styles.buttonDisabled]}
              disabled={!canRender || busy}
              onPress={renderFirstScene}
            >
              <Text style={styles.smallButtonText}>Render Scene 1</Text>
            </Pressable>
          </View>
          {scenes.map((scene) => (
            <View key={scene.id} style={styles.scene}>
              <Text style={styles.sceneTitle}>Scene {scene.order}</Text>
              <Text style={styles.body}>{scene.visual_prompt}</Text>
              <Text style={styles.meta}>Camera: {scene.camera}</Text>
              <Text style={styles.meta}>Overlay: {scene.text_overlay}</Text>
            </View>
          ))}
        </View>
      )}

      {jobs.length > 0 && (
        <View style={styles.panel}>
          <Text style={styles.sectionTitle}>Render queue</Text>
          {jobs.map((job) => (
            <View key={job.id} style={styles.job}>
              <Text style={styles.meta}>Job {job.id.slice(0, 8)}</Text>
              <Text style={styles.body}>{job.status}</Text>
              {job.output_path ? <Text style={styles.meta}>{job.output_path}</Text> : null}
              {job.error ? <Text style={styles.error}>{job.error}</Text> : null}
            </View>
          ))}
        </View>
      )}
    </ScrollView>
  );
}

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {})
    }
  });
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return response.json();
}

function showError(error: unknown) {
  const message = error instanceof Error ? error.message : "Something went wrong";
  if (Platform.OS === "web") {
    window.alert(message);
  } else {
    Alert.alert("AI Video Maker", message);
  }
}

const styles = StyleSheet.create({
  page: {
    width: "100%",
    maxWidth: 980,
    alignSelf: "center",
    padding: 20,
    gap: 16
  },
  header: {
    paddingVertical: 16
  },
  kicker: {
    color: "#2e6f95",
    fontSize: 13,
    fontWeight: "700",
    textTransform: "uppercase"
  },
  title: {
    color: "#101820",
    fontSize: 36,
    fontWeight: "800"
  },
  subtitle: {
    color: "#53616c",
    fontSize: 15,
    marginTop: 8
  },
  panel: {
    backgroundColor: "#ffffff",
    borderColor: "#d8e0e7",
    borderRadius: 8,
    borderWidth: 1,
    padding: 16,
    gap: 12
  },
  label: {
    color: "#2d3740",
    fontSize: 14,
    fontWeight: "700"
  },
  input: {
    minHeight: 104,
    borderColor: "#bdc9d4",
    borderRadius: 8,
    borderWidth: 1,
    padding: 12,
    color: "#101820",
    fontSize: 16,
    textAlignVertical: "top"
  },
  button: {
    minHeight: 48,
    borderRadius: 8,
    backgroundColor: "#0f6b5f",
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 16
  },
  buttonDisabled: {
    opacity: 0.55
  },
  buttonText: {
    color: "#ffffff",
    fontWeight: "800",
    fontSize: 16
  },
  secondaryButton: {
    minHeight: 44,
    borderRadius: 8,
    borderColor: "#0f6b5f",
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 16
  },
  secondaryButtonText: {
    color: "#0f6b5f",
    fontWeight: "800"
  },
  smallButton: {
    minHeight: 36,
    borderRadius: 8,
    backgroundColor: "#1d4f7a",
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 12
  },
  smallButtonText: {
    color: "#ffffff",
    fontWeight: "800"
  },
  sectionTitle: {
    color: "#101820",
    fontSize: 21,
    fontWeight: "800"
  },
  body: {
    color: "#27333d",
    fontSize: 15,
    lineHeight: 22
  },
  meta: {
    color: "#62727f",
    fontSize: 13,
    lineHeight: 19
  },
  listItem: {
    color: "#27333d",
    fontSize: 15,
    paddingVertical: 4
  },
  row: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 12
  },
  scene: {
    borderTopColor: "#e5ebf0",
    borderTopWidth: 1,
    paddingTop: 12,
    gap: 6
  },
  sceneTitle: {
    color: "#101820",
    fontSize: 16,
    fontWeight: "800"
  },
  job: {
    borderTopColor: "#e5ebf0",
    borderTopWidth: 1,
    paddingTop: 10
  },
  error: {
    color: "#b42318",
    fontSize: 13
  }
});
