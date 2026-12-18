package com.myaassistant.dashboard;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class AiPromptControllerTest {
    private AiPromptController controller;
    private MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        controller = new AiPromptController();
        mockMvc = MockMvcBuilders.standaloneSetup(controller).build();
        ReflectionTestUtils.setField(controller, "dashboardAccessToken", "test-video-token");
    }

    @Test
    void rejectsRequestsWithoutValidDashboardToken() throws Exception {
        mockMvc.perform(post("/api/ai-prompts")
                        .contentType("application/json")
                        .content("{\"topic\":\"Hyderabad city\"}"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void reportsMissingGeminiKeyWithoutCallingExternalService() throws Exception {
        ReflectionTestUtils.setField(controller, "geminiApiKey", "");
        mockMvc.perform(post("/api/ai-prompts")
                        .header("X-Video-Access-Token", "test-video-token")
                        .contentType("application/json")
                        .content("{\"topic\":\"Hyderabad city\"}"))
                .andExpect(status().isServiceUnavailable());
    }

    @Test
    void rejectsBlankTopic() throws Exception {
        ReflectionTestUtils.setField(controller, "geminiApiKey", "test-key");
        mockMvc.perform(post("/api/ai-prompts")
                        .header("X-Video-Access-Token", "test-video-token")
                        .contentType("application/json")
                        .content("{\"topic\":\"   \"}"))
                .andExpect(status().isBadRequest());
    }

    @Test
    void rejectsTopicsOverFiveHundredCharacters() throws Exception {
        ReflectionTestUtils.setField(controller, "geminiApiKey", "test-key");
        String longTopic = "x".repeat(501);
        mockMvc.perform(post("/api/ai-prompts")
                        .header("X-Video-Access-Token", "test-video-token")
                        .contentType("application/json")
                        .content("{\"topic\":\"" + longTopic + "\"}"))
                .andExpect(status().isBadRequest());
    }
}
