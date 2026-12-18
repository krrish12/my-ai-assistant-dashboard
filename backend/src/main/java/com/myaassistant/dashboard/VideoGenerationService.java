package com.myaassistant.dashboard;

import java.time.Instant;
import java.util.*;
import java.util.concurrent.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

@Service
public class VideoGenerationService {
  private static final String RUNWAY_BASE = "https://api.dev.runwayml.com/v1";
  private static final String BIGMODEL_BASE = "https://bigmodel.io/v1";

  private final RestClient http = RestClient.create();
  private final ExecutorService executor = Executors.newFixedThreadPool(2);
  private final ConcurrentMap<String, JobState> pipelineJobs = new ConcurrentHashMap<>();

  @Value("${RUNWAY_API_KEY:}") private String runwayApiKey;
  @Value("${BIGMODEL_API_KEY:}") private String bigModelApiKey;
  @Value("${RUNWAY_VIDEO_MODEL:seedance2_5}") private String runwayModel;
  @Value("${BIGMODEL_VIDEO_MODEL:seedance-2.5}") private String bigModelVideoModel;
  @Value("${BIGMODEL_IMAGE_MODEL:}") private String bigModelImageModel;

  public Map<String, Object> create(VideoJobRequest request) {
    String provider = clean(request.provider()).toLowerCase(Locale.ROOT);
    String mode = clean(request.mode()).toLowerCase(Locale.ROOT);
    String prompt = clean(request.prompt());
    if (!Set.of("runway", "bigmodel").contains(provider)) throw new IllegalArgumentException("Provider must be runway or bigmodel.");
    if (!Set.of("text", "image").contains(mode)) throw new IllegalArgumentException("Mode must be text or image.");
    if (prompt.isBlank() || prompt.length() > 1500) throw new IllegalArgumentException("Prompt is required and must be 1,500 characters or fewer.");
    int duration = request.durationSeconds() == null ? 5 : request.durationSeconds();
    if (duration < 4 || duration > 15) throw new IllegalArgumentException("Duration must be between 4 and 15 seconds.");
    String ratio = request.aspectRatio() == null ? "9:16" : request.aspectRatio();
    if (!Set.of("9:16", "16:9", "1:1").contains(ratio)) throw new IllegalArgumentException("Aspect ratio must be 9:16, 16:9, or 1:1.");
    String imageUrl = clean(request.imageUrl());
    if ("image".equals(mode) && !isPublicHttpsUrl(imageUrl)) throw new IllegalArgumentException("Image-to-video requires a public HTTPS image URL.");

    if ("runway".equals(provider)) {
      requireKey(runwayApiKey, "RUNWAY_API_KEY");
      return createRunway(mode, prompt, imageUrl, duration, ratio);
    }
    requireKey(bigModelApiKey, "BIGMODEL_API_KEY");
    if ("image".equals(mode)) return createBigModel(prompt, imageUrl, duration, ratio);
    if (bigModelImageModel.isBlank()) throw new IllegalStateException("Set BIGMODEL_IMAGE_MODEL in Render to enable BigModel text-to-video. BigModel creates a first-frame image before animating it.");
    return createBigModelTextPipeline(prompt, duration, ratio);
  }

  public Map<String, Object> get(String jobId) {
    if (jobId == null || jobId.isBlank()) throw new IllegalArgumentException("Job ID is required.");
    JobState local = pipelineJobs.get(jobId);
    if (local != null) {
      if (local.providerTaskId == null) return local.view();
      Map<String, Object> providerJob = getBigModelTask(local.providerTaskId);
      return mergeProviderResult(local, providerJob);
    }
    if (jobId.startsWith("rw_")) {
      requireKey(runwayApiKey, "RUNWAY_API_KEY");
      return normalizeRunway(getJson(RUNWAY_BASE + "/tasks/" + jobId.substring(3), runwayApiKey, true), jobId, "runway");
    }
    if (jobId.startsWith("bm_")) {
      requireKey(bigModelApiKey, "BIGMODEL_API_KEY");
      return normalizeBigModel(getJson(BIGMODEL_BASE + "/videos/" + jobId.substring(3), bigModelApiKey, false), jobId, "bigmodel");
    }
    throw new IllegalArgumentException("Unknown video job ID.");
  }

  private Map<String, Object> createRunway(String mode, String prompt, String imageUrl, int duration, String ratio) {
    Map<String, Object> body = new LinkedHashMap<>();
    body.put("model", runwayModel);
    body.put("promptText", prompt);
    body.put("ratio", runwayRatio(ratio));
    body.put("duration", Math.min(duration, 10));
    String endpoint = "/text_to_video";
    if ("image".equals(mode)) {
      endpoint = "/image_to_video";
      body.put("promptImage", imageUrl);
    }
    Map<String, Object> response = postJson(RUNWAY_BASE + endpoint, runwayApiKey, body, true, null);
    String providerId = string(response.get("id"));
    if (providerId.isBlank()) throw new IllegalStateException("Runway accepted no task ID.");
    String id = "rw_" + providerId;
    return Map.of("id", id, "provider", "runway", "mode", mode, "status", "queued", "createdAt", Instant.now().toString());
  }

  private Map<String, Object> createBigModel(String prompt, String imageUrl, int duration, String ratio) {
    Map<String, Object> body = new LinkedHashMap<>();
    body.put("model", bigModelVideoModel);
    body.put("prompt", prompt);
    body.put("image", imageUrl);
    body.put("seconds", duration);
    body.put("aspect_ratio", ratio);
    Map<String, Object> response = postJson(BIGMODEL_BASE + "/videos", bigModelApiKey, body, false, UUID.randomUUID().toString());
    String providerId = string(response.get("id"));
    if (providerId.isBlank()) throw new IllegalStateException("BigModel accepted no task ID.");
    String id = "bm_" + providerId;
    return Map.of("id", id, "provider", "bigmodel", "mode", "image", "status", stringOr(response.get("status"), "queued"), "createdAt", Instant.now().toString());
  }

  private Map<String, Object> createBigModelTextPipeline(String prompt, int duration, String ratio) {
    String id = UUID.randomUUID().toString();
    JobState state = new JobState(id, "bigmodel", "text", "preparing_image", Instant.now().toString());
    pipelineJobs.put(id, state);
    executor.submit(() -> {
      try {
        Map<String, Object> imageBody = new LinkedHashMap<>();
        imageBody.put("model", bigModelImageModel);
        imageBody.put("prompt", "Create a polished cinematic first frame for this video. Aspect ratio " + ratio + ". Scene: " + prompt);
        imageBody.put("size", imageSize(ratio));
        imageBody.put("n", 1);
        Map<String, Object> imageResponse = postJson(BIGMODEL_BASE + "/images/generations", bigModelApiKey, imageBody, false, null);
        Object dataValue = imageResponse.get("data");
        if (!(dataValue instanceof List<?> data) || data.isEmpty() || !(data.get(0) instanceof Map<?, ?> first)) {
          throw new IllegalStateException("BigModel image generation returned no image URL.");
        }
        String firstFrame = string(first.get("url"));
        if (!isPublicHttpsUrl(firstFrame)) throw new IllegalStateException("BigModel did not return a public HTTPS first-frame URL.");
        state.status = "starting_video";
        Map<String, Object> videoBody = new LinkedHashMap<>();
        videoBody.put("model", bigModelVideoModel);
        videoBody.put("prompt", prompt);
        videoBody.put("image", firstFrame);
        videoBody.put("seconds", duration);
        videoBody.put("aspect_ratio", ratio);
        Map<String, Object> videoResponse = postJson(BIGMODEL_BASE + "/videos", bigModelApiKey, videoBody, false, UUID.randomUUID().toString());
        state.providerTaskId = string(videoResponse.get("id"));
        if (state.providerTaskId.isBlank()) throw new IllegalStateException("BigModel accepted no video task ID.");
        state.status = stringOr(videoResponse.get("status"), "queued").toLowerCase(Locale.ROOT);
      } catch (Exception error) {
        state.status = "failed";
        state.error = safeMessage(error);
      }
    });
    return Map.of("id", id, "provider", "bigmodel", "mode", "text", "status", "preparing_image", "createdAt", state.createdAt);
  }

  private Map<String, Object> getBigModelTask(String taskId) {
    return getJson(BIGMODEL_BASE + "/videos/" + taskId, bigModelApiKey, false);
  }

  private Map<String, Object> mergeProviderResult(JobState state, Map<String, Object> providerJob) {
    Map<String, Object> normalized = normalizeBigModel(providerJob, state.id, "bigmodel");
    state.status = stringOr(normalized.get("status"), state.status);
    state.videoUrl = string(normalized.get("videoUrl"));
    state.error = string(normalized.get("error"));
    return state.view();
  }

  private Map<String, Object> normalizeRunway(Map<String, Object> data, String id, String provider) {
    String status = stringOr(data.get("status"), "queued").toLowerCase(Locale.ROOT);
    Object output = data.get("output");
    String url = "";
    if (output instanceof List<?> list && !list.isEmpty()) url = string(list.get(0));
    return result(id, provider, status, url, string(data.get("failure")), data.get("progress"));
  }

  private Map<String, Object> normalizeBigModel(Map<String, Object> data, String id, String provider) {
    String status = stringOr(data.get("status"), "queued").toLowerCase(Locale.ROOT);
    Map<?, ?> output = data.get("output") instanceof Map<?, ?> map ? map : Map.of();
    return result(id, provider, status, string(output.get("url")), nestedError(data), data.get("progress"));
  }

  private Map<String, Object> result(String id, String provider, String status, String url, String error, Object progress) {
    Map<String, Object> result = new LinkedHashMap<>();
    result.put("id", id);
    result.put("provider", provider);
    result.put("status", status);
    if (!url.isBlank()) result.put("videoUrl", url);
    if (!error.isBlank()) result.put("error", error);
    if (progress != null) result.put("progress", progress);
    return result;
  }

  private Map<String, Object> postJson(String url, String key, Map<String, Object> body, boolean runway, String idempotencyKey) {
    try {
      var request = http.post().uri(url)
          .contentType(MediaType.APPLICATION_JSON)
          .header("Authorization", "Bearer " + key);
      if (runway) request.header("X-Runway-Version", "2024-11-06");
      if (idempotencyKey != null) request.header("Idempotency-Key", idempotencyKey);
      Map<?, ?> raw = request.body(body).retrieve().body(Map.class);
      return toStringMap(raw);
    } catch (RestClientResponseException e) {
      throw new IllegalStateException("Video provider returned HTTP " + e.getStatusCode().value() + ": " + truncate(e.getResponseBodyAsString()), e);
    }
  }

  private Map<String, Object> getJson(String url, String key, boolean runway) {
    try {
      var request = http.get().uri(url).header("Authorization", "Bearer " + key);
      if (runway) request.header("X-Runway-Version", "2024-11-06");
      return toStringMap(request.retrieve().body(Map.class));
    } catch (RestClientResponseException e) {
      throw new IllegalStateException("Video provider returned HTTP " + e.getStatusCode().value() + ": " + truncate(e.getResponseBodyAsString()), e);
    }
  }

  private static Map<String, Object> toStringMap(Map<?, ?> map) {
    Map<String, Object> result = new LinkedHashMap<>();
    if (map != null) map.forEach((key, value) -> result.put(String.valueOf(key), value));
    return result;
  }
  private static String nestedError(Map<String, Object> data) {
    Object error = data.get("error");
    if (error instanceof Map<?, ?> map) return string(map.get("message"));
    return string(error);
  }
  private static String runwayRatio(String ratio) {
    return switch (ratio) { case "16:9" -> "1280:720"; case "1:1" -> "960:960"; default -> "720:1280"; };
  }
  private static String imageSize(String ratio) {
    return switch (ratio) { case "16:9" -> "1792x1024"; case "1:1" -> "1024x1024"; default -> "1024x1792"; };
  }
  private static boolean isPublicHttpsUrl(String value) {
    return value != null && value.startsWith("https://") && value.length() <= 2048;
  }
  private static String clean(String value) { return value == null ? "" : value.trim(); }
  private static String string(Object value) { return value == null ? "" : String.valueOf(value); }
  private static String stringOr(Object value, String fallback) { String v = string(value); return v.isBlank() ? fallback : v; }
  private static void requireKey(String key, String name) { if (key == null || key.isBlank()) throw new IllegalStateException(name + " is not configured on the backend."); }
  private static String truncate(String value) { return value == null ? "" : value.substring(0, Math.min(value.length(), 500)); }
  private static String safeMessage(Exception error) { return error.getMessage() == null ? "Video generation failed." : truncate(error.getMessage()); }

  private static class JobState {
    final String id, provider, mode, createdAt;
    volatile String status, providerTaskId, videoUrl, error;
    JobState(String id, String provider, String mode, String status, String createdAt) {
      this.id=id; this.provider=provider; this.mode=mode; this.status=status; this.createdAt=createdAt;
    }
    Map<String, Object> view() {
      Map<String, Object> view = new LinkedHashMap<>();
      view.put("id", id); view.put("provider", provider); view.put("mode", mode);
      view.put("status", status); view.put("createdAt", createdAt);
      if (videoUrl != null && !videoUrl.isBlank()) view.put("videoUrl", videoUrl);
      if (error != null && !error.isBlank()) view.put("error", error);
      return view;
    }
  }
}
