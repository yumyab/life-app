// add event listener to all text-to-speech buttons
document.querySelectorAll('.text-to-speech').forEach(function (button) {
    button.addEventListener('click', function () {
        // get the note content from the data-content attribute
        var content = this.getAttribute('data-content');

        // create a new SpeechSynthesisUtterance object
        var utterance = new SpeechSynthesisUtterance(content);

        // set the language and voice for the text to speech function
        utterance.lang = 'en-US';
        utterance.voice = speechSynthesis.getVoices().filter(function (voice) {
            return voice.name === 'Google US English';
        })[0];

        // speak the note content
        speechSynthesis.speak(utterance);
    });
});