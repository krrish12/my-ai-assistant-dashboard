package com.myaassistant.dashboard;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.List;
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/ai-prompts")
@CrossOrigin(origins = {"http://localhost:5173", "https://my-ai-assistant-dashboard-7tq2.onrender.com", "https://my-ai-assistant-dashboard.onrender.com"})
public class AiPromptController {
    private static final String GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent";
    private final RestClient gemini = RestClient.builder().build();

    @Value("${GEMINI_API_KEY:}") private String geminiApiKey;
    @Value("${GEMINI_MODEL:gemini-3.8-flash}") private String geminiModel;
    @Value("${VIDEO_API_ACCESS_TOKEN:}") private String dashboardAccessToken;

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE, produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<Map<String, String>> generate(
            @RequestHeader(value = "X-Video-Access-Token", required = false) String suppliedToken,
            @RequestBody Map<String, String> request) {
        authorize(suppliedToken);
        if (geminiApiKey == null || geminiApiKey.isBlank()) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,
                    "AI prompt generation is not configured yet. Add GEMINI_API_KEY to the backend environment.");
        }

        String topic = request == null ? null : request.get("topic");
        if (topic == null || topic.isBlank()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Enter a video topic first.");
        }
        if (topic.length() > 500) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Keep the topic under 500 characters.");
        }

        String instruction = """
                You are an expert cinematic video-prompt writer. Create one production-ready video-generation prompt in natural Telugu.
                The user's topic may be written in Telugu or English. Understand it and write the complete final prompt in Telugu.
                Include: core concept, visual subject details, setting, mood, lighting, color palette, camera framing and movement,
                a coherent opening, 3-5 sequential scene descriptions, transitions, and a memorable closing shot.
                Make the scenes visually specific and suitable for a short social video. Keep the output focused and directly usable
                by a video renderer and Telugu narration. Do not add analysis, markdown headings, explanations, or mention that you are an AI.
                Do not invent factual claims about real people. Avoid on-screen text, logos, captions, and watermarks unless the topic requires them.
                
                User's video topic:
                """ + topic.trim();

        try {
            Map response = gemini.post()
                    .uri(GEMINI_URL, geminiModel)
                    .header("x-goog-api-key", geminiApiKey)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(Map.of(
                            "contents", List.of(Map.of("role", "user", "parts", List.of(Map.of("text", instruction)))),
                            "generationConfig", Map.of("temperature", 0.8, "maxOutputTokens", 1200)))
                    .retrieve()
                    .body(Map.class);

            String generated = extractText(response);
            if (generated.isBlank()) {
                throw new ResponseStatusException(HttpStatus.BAD_GATEWAY,
                        "Gemini returned an empty prompt. Please try another topic.");
            }
            return ResponseEntity.ok(Map.of("prompt", generated.trim()));
        } catch (RestClientResponseException error) {
            int upstream = error.getStatusCode().value();
            if (upstream == 429) {
                throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS,
                        "Gemini free-tier quota or rate limit reached. Please wait and try again later.");
            }
            if (upstream == 400) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                        "Gemini could not process this topic. Please reword it and try again.");
            }
            if (upstream == 401 || upstream == 403) {
                throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,
                        "Gemini API key was rejected. Check GEMINI_API_KEY in the backend environment.");
            }
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY,
                    "Gemini prompt generation is temporarily unavailable.");
        }
    }

    private String extractText(Map response) {
        if (response == null) return "";
        Object candidatesValue = response.get("candidates");
        if (!(candidatesValue instanceof List<?> candidates) || candidates.isEmpty()) return "";
        Object contentValue = ((Map<?, ?>) candidates.get(0)).get("content");
        if (!(contentValue instanceof Map<?, ?> content)) return "";
        Object partsValue = content.get("parts");
        if (!(partsValue instanceof List<?> parts)) return "";
        StringBuilder result = new StringBuilder();
        for (Object partValue : parts) {
            if (partValue instanceof Map<?, ?> part && part.get("text") instanceof String text) {
                if (!result.isEmpty()) result.append("\n");
                result.append(text);
            }
        }
        return result.toString();
    }

    private void authorize(String suppliedToken) {
        if (dashboardAccessToken == null || dashboardAccessToken.isBlank()) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,
                    "Video access is not configured on the backend.");
        }
        if (suppliedToken == null || !MessageDigest.isEqual(
                dashboardAccessToken.getBytes(StandardCharsets.UTF_8),
                suppliedToken.getBytes(StandardCharsets.UTF_8))) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "A valid video access token is required.");
        }
    }
}
