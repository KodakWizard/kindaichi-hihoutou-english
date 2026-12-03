"""Current movie build authority. Legacy reproduction requires explicit selection."""
import os,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
W=ROOT/'build/Kindaichi-Release-Workspace-2026-11-25'
LEGACY=os.environ.get('KINDAICHI_MOVIE_PROFILE')=='legacy-v3'
if LEGACY:
    SOURCE=W/'Imports/Movie-Subtitles-v3-2026-11-28/movie-subtitles-current-speech-only.json'
    OUT=ROOT/'build/movie-localisation/v3-encoded3'
    NAME='v42MoviesV3Complete1'
    PACKAGE='Kindaichi_Hihoutou_English_Movies_v3_Complete1'
    MOVIE_COUNT,CUE_COUNT=13,193
else:
    active=json.loads((W/'ACTIVE-MOVIE-SUBTITLES.json').read_text())
    assert active['no_earlier_fallback']
    SOURCE=W/active['master']
    OUT=ROOT/active.get('encoded_output','build/movie-localisation/reviewed-237-final1')
    NAME=active.get('build_name','v42ReviewedMoviesFinal1')
    PACKAGE='Kindaichi_Hihoutou_English_Reviewed_Final1'
    MOVIE_COUNT,CUE_COUNT=14,active.get('cue_count',237)
