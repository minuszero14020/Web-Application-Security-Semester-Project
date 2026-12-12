document.getElementById("loginForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    await apiFetch("/auth/login", {
      method: "POST",
      body: JSON.stringify({
        username: document.getElementById("loginUser").value.trim(),
        password: document.getElementById("loginPass").value,
      }),
    });
    window.location.href = "dashboard.html";
  } catch (err) {
    showAlert("authAlert", err.message, "danger");
  }
});

document.getElementById("registerForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const res = await apiFetch("/auth/register", {
      method: "POST",
      body: JSON.stringify({
        full_name: document.getElementById("regName").value.trim(),
        username: document.getElementById("regUser").value.trim(),
        email: document.getElementById("regEmail").value.trim(),
        phone: document.getElementById("regPhone").value.trim(),
        password: document.getElementById("regPass").value,
      }),
    });
    showAlert("authAlert", `Registered ${res.user.username}. You can now sign in.`, "success");
  } catch (err) {
    showAlert("authAlert", err.message, "danger");
  }
});
