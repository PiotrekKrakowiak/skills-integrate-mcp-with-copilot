document.addEventListener("DOMContentLoaded", () => {
  const activitiesList = document.getElementById("activities-list");
  const activitySelect = document.getElementById("activity");
  const signupForm = document.getElementById("signup-form");
  const messageDiv = document.getElementById("message");
  const accountButton = document.getElementById("account-button");
  const accountMenu = document.getElementById("account-menu");
  const accountLabel = document.getElementById("account-label");
  const loginButton = document.getElementById("login-button");
  const logoutButton = document.getElementById("logout-button");
  const loginDialog = document.getElementById("login-dialog");
  const loginForm = document.getElementById("login-form");
  const loginError = document.getElementById("login-error");
  const submitLogin = document.getElementById("submit-login");
  let token = sessionStorage.getItem("teacherToken");
  let username = null;

  function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, (character) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;",
      '"': "&quot;", "'": "&#39;",
    }[character]));
  }

  function updateAccount() {
    const loggedIn = Boolean(username);
    accountLabel.textContent = loggedIn ? username : "Teacher account";
    loginButton.classList.toggle("hidden", loggedIn);
    logoutButton.classList.toggle("hidden", !loggedIn);
    signupForm.classList.toggle("hidden", !loggedIn);
    document.getElementById("login-notice").classList.toggle("hidden", loggedIn);
  }

  function clearSession() {
    token = null;
    username = null;
    sessionStorage.removeItem("teacherToken");
    signupForm.reset();
    updateAccount();
    document.querySelectorAll(".delete-btn").forEach((button) => button.remove());
  }

  async function teacherFetch(url, options = {}) {
    const response = await fetch(url, {
      ...options,
      headers: { ...options.headers, Authorization: `Bearer ${token}` },
    });
    if (response.status === 401) {
      clearSession();
    }
    return response;
  }

  function showMessage(message, type) {
    messageDiv.textContent = message;
    messageDiv.className = type;
  }

  accountButton.addEventListener("click", () => {
    const opened = accountMenu.classList.toggle("hidden") === false;
    accountButton.setAttribute("aria-expanded", String(opened));
  });

  function closeAccountMenu() {
    accountMenu.classList.add("hidden");
    accountButton.setAttribute("aria-expanded", "false");
  }

  document.addEventListener("click", (event) => {
    if (!event.target.closest(".account-controls")) closeAccountMenu();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeAccountMenu();
  });

  loginButton.addEventListener("click", () => {
    closeAccountMenu();
    loginError.classList.add("hidden");
    loginDialog.showModal();
  });
  document.getElementById("cancel-login").addEventListener("click", () => {
    loginDialog.close();
  });
  loginDialog.addEventListener("close", () => {
    loginForm.reset();
    accountButton.focus();
  });

  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    submitLogin.disabled = true;
    loginError.classList.add("hidden");
    try {
      const response = await fetch("/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username: document.getElementById("username").value,
          password: document.getElementById("password").value,
        }),
      });
      const result = await response.json();
      if (!response.ok) {
        loginError.textContent = typeof result.detail === "string"
          ? result.detail : "Unable to log in. Check your username and password.";
        loginError.classList.remove("hidden");
        return;
      }
      sessionStorage.setItem("teacherToken", result.token);
      token = result.token;
      username = result.username;
      updateAccount();
      loginDialog.close();
      showMessage("Logged in. You can now manage student registrations.", "success");
      await fetchActivities();
    } catch (error) {
      loginError.textContent = "Unable to log in. Please try again.";
      loginError.classList.remove("hidden");
      console.error("Error logging in:", error);
    } finally {
      submitLogin.disabled = false;
    }
  });

  logoutButton.addEventListener("click", async () => {
    closeAccountMenu();
    logoutButton.disabled = true;
    try {
      const response = await teacherFetch("/auth/logout", { method: "POST" });
      if (!response.ok && response.status !== 401) {
        throw new Error("The server could not end the session.");
      }
      clearSession();
      showMessage("Logged out.", "info");
    } catch (error) {
      showMessage("Unable to log out. Please try again.", "error");
      console.error("Error logging out:", error);
    } finally {
      logoutButton.disabled = false;
    }
  });

  // Function to fetch activities from API
  async function fetchActivities() {
    try {
      const response = await fetch("/activities");
      if (!response.ok) throw new Error("Unable to fetch activities.");
      const activities = await response.json();

      // Clear loading message
      activitiesList.innerHTML = "";
      const selectedActivity = activitySelect.value;
      activitySelect.innerHTML = '<option value="">-- Select an activity --</option>';

      // Populate activities list
      Object.entries(activities).forEach(([name, details]) => {
        const activityCard = document.createElement("div");
        activityCard.className = "activity-card";

        const spotsLeft =
          details.max_participants - details.participants.length;

        // Create participants HTML with delete icons instead of bullet points
        const participantsHTML =
          details.participants.length > 0
            ? `<div class="participants-section">
              <h5>Participants:</h5>
              <ul class="participants-list">
                ${details.participants
                  .map(
                    (email) =>
                      `<li><span class="participant-email">${escapeHtml(email)}</span>${
                        username
                          ? `<button class="delete-btn" data-activity="${escapeHtml(name)}" data-email="${escapeHtml(email)}" aria-label="Unregister ${escapeHtml(email)}">&#10060;</button>`
                          : ""
                      }</li>`
                  )
                  .join("")}
              </ul>
            </div>`
            : `<p><em>No participants yet</em></p>`;

        activityCard.innerHTML = `
          <h4>${escapeHtml(name)}</h4>
          <p>${escapeHtml(details.description)}</p>
          <p><strong>Schedule:</strong> ${escapeHtml(details.schedule)}</p>
          <p><strong>Availability:</strong> ${spotsLeft} spots left</p>
          <div class="participants-container">
            ${participantsHTML}
          </div>
        `;

        activitiesList.appendChild(activityCard);

        // Add option to select dropdown
        const option = document.createElement("option");
        option.value = name;
        option.textContent = name;
        activitySelect.appendChild(option);
      });
      activitySelect.value = selectedActivity;

      // Add event listeners to delete buttons
      document.querySelectorAll(".delete-btn").forEach((button) => {
        button.addEventListener("click", handleUnregister);
      });
    } catch (error) {
      activitiesList.innerHTML =
        "<p>Failed to load activities. Please try again later.</p>";
      console.error("Error fetching activities:", error);
    }
  }

  // Handle unregister functionality
  async function handleUnregister(event) {
    const button = event.target;
    const activity = button.getAttribute("data-activity");
    const email = button.getAttribute("data-email");

    try {
      const response = await teacherFetch(
        `/activities/${encodeURIComponent(
          activity
        )}/unregister?email=${encodeURIComponent(email)}`,
        {
          method: "DELETE",
        }
      );

      const result = await response.json();

      if (response.ok) {
        messageDiv.textContent = result.message;
        messageDiv.className = "success";

        // Refresh activities list to show updated participants
        fetchActivities();
      } else {
        messageDiv.textContent = result.detail || "An error occurred";
        messageDiv.className = "error";
      }

      messageDiv.classList.remove("hidden");

      // Hide message after 5 seconds
      setTimeout(() => {
        messageDiv.classList.add("hidden");
      }, 5000);
    } catch (error) {
      messageDiv.textContent = "Failed to unregister. Please try again.";
      messageDiv.className = "error";
      messageDiv.classList.remove("hidden");
      console.error("Error unregistering:", error);
    }
  }

  // Handle form submission
  signupForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const email = document.getElementById("email").value;
    const activity = document.getElementById("activity").value;

    try {
      const response = await teacherFetch(
        `/activities/${encodeURIComponent(
          activity
        )}/signup?email=${encodeURIComponent(email)}`,
        {
          method: "POST",
        }
      );

      const result = await response.json();

      if (response.ok) {
        messageDiv.textContent = result.message;
        messageDiv.className = "success";
        signupForm.reset();

        // Refresh activities list to show updated participants
        fetchActivities();
      } else {
        messageDiv.textContent = result.detail || "An error occurred";
        messageDiv.className = "error";
      }

      messageDiv.classList.remove("hidden");

      // Hide message after 5 seconds
      setTimeout(() => {
        messageDiv.classList.add("hidden");
      }, 5000);
    } catch (error) {
      messageDiv.textContent = "Failed to sign up. Please try again.";
      messageDiv.className = "error";
      messageDiv.classList.remove("hidden");
      console.error("Error signing up:", error);
    }
  });

  // Initialize app
  async function initialize() {
    if (token) {
      try {
        const response = await teacherFetch("/auth/me");
        if (response.ok) {
          username = (await response.json()).username;
        } else if (response.status !== 401) {
          throw new Error("Unable to verify teacher session.");
        }
      } catch (error) {
        clearSession();
        showMessage("Unable to restore teacher login. Please log in again.", "error");
        console.error("Error restoring teacher session:", error);
      }
    }
    updateAccount();
    await fetchActivities();
  }
  initialize();
});
