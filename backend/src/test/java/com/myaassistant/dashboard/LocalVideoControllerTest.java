package com.myaassistant.dashboard;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class LocalVideoControllerTest {
    private LocalVideoController controller;
    private MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        controller = new LocalVideoController();
        mockMvc = MockMvcBuilders.standaloneSetup(controller).build();
    }

    @Test
    void rejectsRequestsWhenDashboardTokenIsNotConfigured() throws Exception {
        ReflectionTestUtils.setField(controller, "dashboardAccessToken", "");
        mockMvc.perform(get("/api/local-videos/job-123"))
                .andExpect(status().isServiceUnavailable());
    }

    @Test
    void rejectsInvalidDashboardToken() throws Exception {
        ReflectionTestUtils.setField(controller, "dashboardAccessToken", "expected-secret");
        mockMvc.perform(get("/api/local-videos/job-123")
                        .header("X-Video-Access-Token", "wrong-secret"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void reportsMissingPythonConfigurationWithoutCallingUpstream() throws Exception {
        ReflectionTestUtils.setField(controller, "dashboardAccessToken", "expected-secret");
        ReflectionTestUtils.setField(controller, "pythonServiceUrl", "");
        ReflectionTestUtils.setField(controller, "pythonAccessToken", "");
        mockMvc.perform(get("/api/local-videos/job-123")
                        .header("X-Video-Access-Token", "expected-secret"))
                .andExpect(status().isServiceUnavailable());
    }

    @Test
    void normalizesTrailingSlashesFromPythonServiceUrl() {
        ReflectionTestUtils.setField(controller, "pythonServiceUrl", " https://renderer.example/ ");
        String normalized = ReflectionTestUtils.invokeMethod(controller, "pythonServiceBaseUrl");
        assertEquals("https://renderer.example", normalized);
    }
}
