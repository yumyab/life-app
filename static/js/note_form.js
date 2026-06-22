// note_form.js
console.log("note_form.js loaded");
// Function to handle the creation of a new folder
function createFolder() {
  const folderName = document.getElementById("new-folder-name").value.trim();
  if (folderName !== "") {
    // Send an AJAX request to create the new folder
    fetch("/notes/create-folder/", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": getCookie("csrftoken"),
      },
      body: JSON.stringify({ name: folderName }),
    })
      .then((response) => response.json())
      .then((data) => {
        if (data.success) {
          // If the folder is successfully created, add it to the folder select dropdown
          const folderSelect = document.getElementById("folder");
          const option = document.createElement("option");
          option.value = data.folder.id;
          option.textContent = data.folder.name;
          folderSelect.appendChild(option);
          folderSelect.value = data.folder.id;
          // Clear the folder name input field and hide the modal
          document.getElementById("new-folder-name").value = "";
          $("#createFolderModal").modal("hide");
        } else {
          // If folder creation fails, display an error message
          alert("Failed to create folder.");
        }
      })
      .catch((error) => {
        console.error("Error:", error);
        alert("An error occurred while creating the folder.");
      });
  }
}

// Function to handle the deletion of a note
function deleteNote() {
  const confirmed = confirm("Are you sure you want to delete this note?");
  if (confirmed) {
    // If the user confirms the deletion, submit the form with a hidden input field
    const form = document.createElement("form");
    form.method = "POST";
    form.action = window.location.href;
    const csrfInput = document.createElement("input");
    csrfInput.type = "hidden";
    csrfInput.name = "csrfmiddlewaretoken";
    csrfInput.value = getCookie("csrftoken");
    form.appendChild(csrfInput);
    const deleteInput = document.createElement("input");
    deleteInput.type = "hidden";
    deleteInput.name = "delete";
    deleteInput.value = "true";
    form.appendChild(deleteInput);
    document.body.appendChild(form);
    form.submit();
  }
}

// Function to handle the submission of the note form
function submitNoteForm(event) {
  event.preventDefault();
  const form = event.target;
  const formData = new FormData(form);
  const xhr = new XMLHttpRequest();
  xhr.open(form.method, form.action);
  xhr.setRequestHeader("X-CSRFToken", getCookie("csrftoken"));
  xhr.onload = function () {
    if (xhr.status === 200) {
      // If the form is successfully submitted, redirect to the note list page
      window.location.href = "/notes/";
    } else {
      // If form submission fails, display an error message
      alert("Failed to save the note.");
    }
  };
  xhr.send(formData);
}

// Helper function to get the CSRF token from the cookie
function getCookie(name) {
  let cookieValue = null;
  if (document.cookie && document.cookie !== "") {
    const cookies = document.cookie.split(";");
    for (let i = 0; i < cookies.length; i++) {
      const cookie = cookies[i].trim();
      if (cookie.substring(0, name.length + 1) === name + "=") {
        cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
        break;
      }
    }
  }
  return cookieValue;
}

// Event listener for the create folder button
document
  .getElementById("create-folder-btn")
  .addEventListener("click", createFolder);

// Event listener for the delete note button
document.getElementById("delete-note").addEventListener("click", deleteNote);

// Event listener for the note form submission
document.querySelector(".note-form").addEventListener("submit", submitNoteForm);

// Event delegation for folder selection
document.addEventListener("click", function (event) {
  if (event.target.classList.contains("dropdown-item")) {
    event.preventDefault();
    const folderName = event.target.textContent;
    const folderId = event.target.getAttribute("data-folder-id");
    document.getElementById("folder-input").value = folderName;
    document.getElementById("folder-id").value = folderId;
  }
});

// Event listener for folder creation
document
  .getElementById("folder-input")
  .addEventListener("keypress", function (event) {
    if (event.key === "Enter") {
      event.preventDefault();
      const folderName = this.value.trim();
      if (folderName !== "") {
        // Create a new folder
        createFolder(folderName);
      }
    }
  });

document
  .getElementById("generate-word-salad")
  .addEventListener("click", function () {
    const noteContent = document.getElementById("content").value;
    const csrfToken = document.querySelector(
      'input[name="csrfmiddlewaretoken"]'
    ).value;
    const cursorPosition = document.getElementById("content").selectionStart;

    fetch(`/generate-word-salad/`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken,
      },
      body: JSON.stringify({ content: noteContent }),
    })
      .then((response) => response.json())
      .then((data) => {
        if (data.error) {
          console.error("Error generating word salad:", data.error);
        } else {
          const noteTextarea = document.getElementById("content");
          const currentContent = noteTextarea.value;
          const newContent =
            currentContent.slice(0, cursorPosition) +
            data.word_salad +
            currentContent.slice(cursorPosition);
          noteTextarea.value = newContent;
          noteTextarea.selectionStart = noteTextarea.selectionEnd =
            cursorPosition + data.word_salad.length;
          noteTextarea.focus();
        }
      })
      .catch((error) => {
        console.error("Error generating word salad:", error);
      });
  });
