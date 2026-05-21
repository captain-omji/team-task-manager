const form = document.querySelector("#adminCreateUserForm");
const message = document.querySelector("#adminMessage");

function formData(formElement) {
  return Object.fromEntries(new FormData(formElement).entries());
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  message.textContent = "";

  try {
    const response = await fetch("/api/admin/create-user", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(formData(form)),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "Could not create user.");
    }
    form.reset();
    message.style.color = "green";
    message.textContent = data.message;
  } catch (error) {
    message.style.color = "red";
    message.textContent = error.message;
  }
});
