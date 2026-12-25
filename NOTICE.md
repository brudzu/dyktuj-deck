# Components

Dyktuj for Decky Loader is an independent project. Steam and Steam Deck are trademarks of Valve.

* [whisper.cpp 1.9.6](https://github.com/ggml-org/whisper.cpp/tree/v1.9.6) and ggml are compiled for x86-64. The MIT notice ships in `bin/WHISPER-LICENSE`. The build script pins the release archive and the CPU features. The CLI uses the GCC runtime with its runtime library exception.
* [Whisper](https://github.com/openai/whisper) by OpenAI, MIT. Models are separate downloads from [ggerganov/whisper.cpp](https://huggingface.co/ggerganov/whisper.cpp). See the [Whisper license](https://github.com/openai/whisper/blob/main/LICENSE).
* [Decky Loader API](https://github.com/SteamDeckHomebrew/loader-api) 1.2.0, LGPL 2.1. The installer contains the API notice and the original TypeScript files. The [Decky UI library](https://github.com/SteamDeckHomebrew/decky-frontend-lib) and React are provided by the host. To replace the API module, change the package in the source checkout and rebuild the frontend with pnpm.
* [react-icons](https://github.com/react-icons/react-icons), MIT. [Font Awesome Free icons](https://fontawesome.com/) by Fonticons, Inc. are included as React components under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
* PipeWire, FFmpeg and Python are supplied by SteamOS. No sample recordings, pretrained models, user notes or screenshots are part of the installer.
