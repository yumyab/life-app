document.addEventListener("DOMContentLoaded", function () {
  const oceanCanvas = document.getElementById("ocean-canvas");
  const searchInput = document.getElementById("search-input");
  const createNoteBtn = document.getElementById("create-note-btn");
  const createFolderBtn = document.getElementById("create-folder-btn");

  const stage = new Konva.Stage({
    container: "ocean-canvas",
    width: oceanCanvas.clientWidth,
    height: oceanCanvas.clientHeight,
    draggable: true,
  });

  const notesLayer = new Konva.Layer();
  const foldersLayer = new Konva.Layer();
  const connectionsLayer = new Konva.Layer();

  stage.add(notesLayer);
  stage.add(foldersLayer);
  stage.add(connectionsLayer);

  let notes = [];
  let folders = [];
  let staticUrl = "";

  // Fetch the STATIC_URL value from Django
  fetch("/get-static-url/")
    .then((response) => response.json())
    .then((data) => {
      staticUrl = data.static_url;

      // Fetch notes and folders from the server
      fetchNotesAndFolders();
    })
    .catch((error) => {
      console.error("Error fetching STATIC_URL:", error);
    });

  // Event listener for creating a new note
  createNoteBtn.addEventListener("click", createNote);

  // Event listener for creating a new folder
  createFolderBtn.addEventListener("click", createFolder);

  // Event listener for search input
  searchInput.addEventListener("input", searchNotes);

  // Function to fetch notes and folders from the server
  function fetchNotesAndFolders() {
    fetch("/api/notes/")
      .then((response) => response.json())
      .then((data) => {
        notes = data;
        renderNotes();
      })
      .catch((error) => {
        console.error("Error fetching notes:", error);
      });

    fetch("/api/folders/")
      .then((response) => response.json())
      .then((data) => {
        folders = data;
        renderFolders();
      })
      .catch((error) => {
        console.error("Error fetching folders:", error);
      });
  }

  // Function to create a new note
  function createNote() {
    const noteTitle = prompt("Enter the note title:");
    const noteContent = prompt("Enter the note content:");
    const imagePath = prompt("Enter the image path (optional):");
    const tags = prompt("Enter comma-separated tags (optional):")
      .split(",")
      .map((tag) => tag.trim());

    if (noteTitle && noteContent) {
      fetch("/api/notes/", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCookie("csrftoken"),
        },
        body: JSON.stringify({
          title: noteTitle,
          content: noteContent,
          image_url: imagePath,
          tags: tags,
        }),
      })
        .then((response) => response.json())
        .then((data) => {
          notes.push(data);
          renderNotes();
        })
        .catch((error) => {
          console.error("Error creating note:", error);
        });
    }
  }

  // Function to create a new folder
  function createFolder() {
    const folderName = prompt("Enter the folder name:");

    if (folderName) {
      fetch("/api/folders/", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCookie("csrftoken"),
        },
        body: JSON.stringify({
          name: folderName,
        }),
      })
        .then((response) => response.json())
        .then((data) => {
          folders.push(data);
          renderFolders();
        })
        .catch((error) => {
          console.error("Error creating folder:", error);
        });
    }
  }

  async function getRandomSVG() {
    try {
      const response = await fetch("/list-node-files/");
      const svgFiles = await response.json();
      const randomIndex = Math.floor(Math.random() * svgFiles.length);
      const fileName = svgFiles[randomIndex];
      const svgResponse = await fetch(`/static/node/${fileName}`);
      const svgData = await svgResponse.text();
      return svgData;
    } catch (error) {
      console.error("Error fetching SVG files:", error);
      return null;
    }
  }

  // Function to render notes on the canvas
  function renderNotes() {
    notesLayer.destroyChildren();

    notes.forEach((note) => {
      const noteNode = new Konva.Group({
        x: note.position_x || Math.random() * (stage.width() - 100),
        y: note.position_y || Math.random() * (stage.height() - 100),
        draggable: true,
      });

      noteNode.on("dragstart", function () {
        this.moveToTop();
      });

      noteNode.on("dragend", function () {
        const position = noteNode.position();
        fetch(`/api/notes/${note.id}/`, {
          method: "PATCH",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": getCookie("csrftoken"),
          },
          body: JSON.stringify({
            position_x: position.x,
            position_y: position.y,
          }),
        })
          .then((response) => response.json())
          .then((data) => {
            note.position_x = data.position_x;
            note.position_y = data.position_y;
          })
          .catch((error) => {
            console.error("Error updating note position:", error);
          });

        const nearestFolder = findNearestFolder(noteNode.position());
        if (nearestFolder) {
          const distance = noteNode
            .position()
            .distanceTo(nearestFolder.position());
          if (distance <= 100) {
            fetch(`/api/notes/${note.id}/`, {
              method: "PATCH",
              headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCookie("csrftoken"),
              },
              body: JSON.stringify({
                folder: nearestFolder.id(),
              }),
            })
              .then((response) => response.json())
              .then((data) => {
                note.folder = data.folder;
                drawConnectingLine(noteNode, nearestFolder);
              })
              .catch((error) => {
                console.error("Error updating note folder:", error);
              });
          } else {
            fetch(`/api/notes/${note.id}/`, {
              method: "PATCH",
              headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCookie("csrftoken"),
              },
              body: JSON.stringify({
                folder: null,
              }),
            })
              .then((response) => response.json())
              .then((data) => {
                note.folder = data.folder;
                removeConnectingLine(noteNode);
              })
              .catch((error) => {
                console.error("Error updating note folder:", error);
              });
          }
        } else {
          fetch(`/api/notes/${note.id}/`, {
            method: "PATCH",
            headers: {
              "Content-Type": "application/json",
              "X-CSRFToken": getCookie("csrftoken"),
            },
            body: JSON.stringify({
              folder: null,
            }),
          })
            .then((response) => response.json())
            .then((data) => {
              note.folder = data.folder;
              removeConnectingLine(noteNode);
            })
            .catch((error) => {
              console.error("Error updating note folder:", error);
            });
        }
      });

      noteNode.on("click", function () {
        window.location.href = `/notes/${note.id}/edit/`;
      });

      if (note.image_url) {
        const noteImage = new Konva.Image({
          width: 100,
          height: 100,
        });

        const imageObj = new Image();
        imageObj.onload = function () {
          noteImage.image(imageObj);
          notesLayer.draw();
        };
        imageObj.src = note.image_url;

        noteNode.add(noteImage);
      } else {
        const noteText = new Konva.Text({
          text: note.title,
          fontSize: 16,
          fill: "black",
        });

        noteNode.add(noteText);
      }

      notesLayer.add(noteNode);

      if (note.folder) {
        const folderNode = foldersLayer.findOne(`#folder-${note.folder}`);
        if (folderNode) {
          drawConnectingLine(noteNode, folderNode);
        }
      }
    });

    notesLayer.draw();
  }

  function renderFolders() {
    foldersLayer.destroyChildren();

    for (const folder of folders) {
      const folderNode = new Konva.Group({
        x: folder.position_x || Math.random() * (stage.width() - 100),
        y: folder.position_y || Math.random() * (stage.height() - 100),
        draggable: true,
        id: `folder-${folder.id}`,
      });

      folderNode.on("dragstart", function () {
        this.moveToTop();
      });

      folderNode.on("dragend", function () {
        const position = folderNode.position();
        fetch(`/api/folders/${folder.id}/`, {
          method: "PATCH",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": getCookie("csrftoken"),
          },
          body: JSON.stringify({
            position_x: position.x,
            position_y: position.y,
          }),
        })
          .then((response) => response.json())
          .then((data) => {
            folder.position_x = data.position_x;
            folder.position_y = data.position_y;
          })
          .catch((error) => {
            console.error("Error updating folder position:", error);
          });
      });

      const pastelColor = getRandomPastelColor();

      const squigglyShape = new Konva.Shape({
        sceneFunc: function (context, shape) {
          context.beginPath();
          context.moveTo(0, 0);

          for (let i = 0; i < 10; i++) {
            const x = Math.random() * 100;
            const y = Math.random() * 100;
            context.lineTo(x, y);
            context.quadraticCurveTo(
              Math.random() * 100,
              Math.random() * 100,
              x,
              y
            );
          }

          context.closePath();
          context.fillStrokeShape(shape);
        },
        fill: pastelColor,
        stroke: "black",
        strokeWidth: 2,
      });

      const folderText = new Konva.Text({
        text: folder.name,
        fontSize: 16,
        fill: "black",
        align: "center",
        verticalAlign: "middle",
        offsetY: 60,
      });

      folderNode.add(squigglyShape);
      folderNode.add(folderText);

      foldersLayer.add(folderNode);
    }

    foldersLayer.draw();
  }

  // Function to find the nearest folder to a given position
  function findNearestFolder(position) {
    let nearestFolder = null;
    let minDistance = Infinity;

    foldersLayer.find(".folder").forEach(function (folderNode) {
      const distance = folderNode.position().distanceTo(position);

      if (distance < minDistance) {
        minDistance = distance;
        nearestFolder = folderNode;
      }
    });

    return nearestFolder;
  }

  // Function to draw a connecting line between a note and a folder
  function drawConnectingLine(noteNode, folderNode) {
    const line = new Konva.Line({
      points: [
        noteNode.x() + noteNode.width() / 2,
        noteNode.y() + noteNode.height() / 2,
        folderNode.x() + folderNode.width() / 2,
        folderNode.y() + folderNode.height() / 2,
      ],
      stroke: "black",
      strokeWidth: 2,
    });

    connectionsLayer.add(line);
    connectionsLayer.draw();
  }

  // Function to remove the connecting line between a note and a folder
  function removeConnectingLine(noteNode) {
    connectionsLayer.find("Line").forEach(function (line) {
      const startPos = { x: line.points()[0], y: line.points()[1] };
      const endPos = { x: line.points()[2], y: line.points()[3] };

      if (
        startPos.x === noteNode.x() + noteNode.width() / 2 &&
        startPos.y === noteNode.y() + noteNode.height() / 2
      ) {
        line.destroy();
      }
    });

    connectionsLayer.draw();
  }

  // Function to generate a random pastel color
  function getRandomPastelColor() {
    const hue = Math.floor(Math.random() * 360);
    return `hsl(${hue}, 80%, 80%)`;
  }

  // Function to search notes based on title
  function searchNotes() {
    const searchTerm = searchInput.value.toLowerCase();
    const filteredNotes = notes.filter((note) =>
      note.title.toLowerCase().includes(searchTerm)
    );
    renderNotes(filteredNotes);
  }

  // Function to get the CSRF token from a cookie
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

  // Add event listener for stage wheel event to handle zooming
  stage.on("wheel", (e) => {
    e.evt.preventDefault();
    const oldScale = stage.scaleX();
    const pointer = stage.getPointerPosition();

    const mousePointTo = {
      x: (pointer.x - stage.x()) / oldScale,
      y: (pointer.y - stage.y()) / oldScale,
    };

    let direction = e.evt.deltaY > 0 ? 1 : -1;
    if (e.evt.ctrlKey) {
      direction = -direction;
    }

    const newScale = direction > 0 ? oldScale * 1.1 : oldScale / 1.1;

    stage.scale({ x: newScale, y: newScale });

    const newPos = {
      x: pointer.x - mousePointTo.x * newScale,
      y: pointer.y - mousePointTo.y * newScale,
    };
    stage.position(newPos);
    stage.batchDraw();
  });
});
