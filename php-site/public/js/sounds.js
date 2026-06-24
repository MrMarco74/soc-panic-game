/**
 * SOC-PANIC Sound Management System
 */
window.gameSounds = {
    sounds: {},
    init: function() {
        console.log("Initializing Cyber-Acoustics...");
        const list = [
            'click', 'buy', 'play', 'discard', 'draw', 'damage', 'gain', 
            'phase', 'notification', 'synergy', 'dice_roll', 'dice_pos', 
            'dice_neg', 'game_won', 'game_lost', 'lobby_sound', 'blocked', 'counter'
        ];
        
        list.forEach(name => {
            const audio = new Audio(`/audio/EPIDEMIC/${name}.ogg`);
            audio.preload = 'auto';
            if (name === 'lobby_sound') {
                audio.loop = true;
                audio.volume = 0.4;
            }
            this.sounds[name] = audio;
        });
    },
    play: function(name) {
        if (this.sounds[name]) {
            // Reset to start if already playing (for rapid clicks)
            this.sounds[name].currentTime = 0;
            this.sounds[name].play().catch(e => {
                // Autoplay policy might block this until user interaction
                console.debug("Sound blocked by browser policy:", name);
            });
        }
    },
    stop: function(name) {
        if (this.sounds[name]) {
            this.sounds[name].pause();
            this.sounds[name].currentTime = 0;
        }
    },
    stopAll: function() {
        Object.values(this.sounds).forEach(s => {
            s.pause();
            s.currentTime = 0;
        });
    }
};

// Initialize immediately
window.gameSounds.init();
