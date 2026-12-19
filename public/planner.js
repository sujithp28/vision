"use strict";

document.getElementById('videoPlannerForm').addEventListener('submit', async function(e) {
    e.preventDefault();

    // Get form values
    const prompt = document.getElementById('prompt').value.trim();
    const targetAudience = document.getElementById('target_audience').value.trim() || null;
    const videoLength = document.getElementById('video_length').value ? parseInt(document.getElementById('video_length').value) : null;
    const educationalGoal = document.getElementById('educational_goal').value.trim() || null;
    const includeActivities = document.getElementById('include_activities').checked;
    const includeAssessment = document.getElementById('include_assessment').checked;

    // Validate
    if (!prompt) {
        showError('Please enter a video topic or idea');
        return;
    }

    // Show loading state
    showLoading();
    hideResults();
    hideError();

    // Disable button
    const submitBtn = document.getElementById('submitBtn');
    submitBtn.disabled = true;
    submitBtn.textContent = 'Generating...';

    try {
        // Prepare request data
        const requestData = {
            prompt: prompt,
            target_audience: targetAudience,
            video_length: videoLength,
            educational_goal: educationalGoal,
            include_activities: includeActivities,
            include_assessment: includeAssessment
        };

        // Call the API
        const response = await fetch('/api/v1/video/planner/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(requestData)
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const data = await response.json();

        // Display results
        displayResult(data);

    } catch (error) {
        console.error('Error:', error);
        showError('Failed to generate video plan. Please try again.');
    } finally {
        // Hide loading and re-enable button
        hideLoading();
        submitBtn.disabled = false;
        submitBtn.textContent = 'Generate Video Plan';
    }
});

function showLoading() {
    document.getElementById('loading').style.display = 'block';
}

function hideLoading() {
    document.getElementById('loading').style.display = 'none';
}

function showError(message) {
    const errorDiv = document.getElementById('error');
    errorDiv.textContent = message;
    errorDiv.style.display = 'block';
}

function hideError() {
    document.getElementById('error').style.display = 'none';
}

function hideResults() {
    document.getElementById('result').style.display = 'none';
}

function displayResult(data) {
    const resultDiv = document.getElementById('result');
    const videoPlanDiv = document.getElementById('videoPlan');
    const promptUsedDiv = document.getElementById('promptUsed');
    const modelUsedDiv = document.getElementById('modelUsed');

    // Model output is untrusted: render it without parsing HTML (S3).
    renderMarkdown(data.video_plan, videoPlanDiv);
    promptUsedDiv.textContent = `Prompt used: ${data.prompt_used.substring(0, 100)}...`;
    modelUsedDiv.textContent = `Model used: ${data.model_used}`;

    resultDiv.style.display = 'block';
}
