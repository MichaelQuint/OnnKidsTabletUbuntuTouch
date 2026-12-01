// Halium 12's PulseAudio-backed AudioRecord omits acquireAudioSessionId.
// Its destructor still calls releaseAudioSessionId, which waits for AudioFlinger.
// Only the camera service on this build loads this compatibility library.
enum audio_session_t : int;

namespace android {
class AudioSystem {
public:
    static void releaseAudioSessionId(audio_session_t session, int pid);
};

void AudioSystem::releaseAudioSessionId(audio_session_t, int) {}
}
