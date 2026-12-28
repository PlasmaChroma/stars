set(CMAKE_SYSTEM_NAME Windows)
set(CMAKE_SYSTEM_PROCESSOR x86_64)

set(CMAKE_C_COMPILER x86_64-w64-mingw32-gcc)

# MSYS2 on Windows prefixes gcc but not the binutils, so fall back to the
# plain names there. Elsewhere the plain names are the host's own tools.
foreach(STARS_TOOL RC_COMPILER:windres AR:ar RANLIB:ranlib NM:nm STRIP:strip)
    string(REPLACE ":" ";" STARS_TOOL "${STARS_TOOL}")
    list(GET STARS_TOOL 0 STARS_TOOL_VAR)
    list(GET STARS_TOOL 1 STARS_TOOL_NAME)
    set(CMAKE_${STARS_TOOL_VAR} x86_64-w64-mingw32-${STARS_TOOL_NAME})
    if(CMAKE_HOST_WIN32)
        find_program(STARS_MINGW_${STARS_TOOL_VAR}
            NAMES x86_64-w64-mingw32-${STARS_TOOL_NAME} ${STARS_TOOL_NAME})
        if(STARS_MINGW_${STARS_TOOL_VAR})
            set(CMAKE_${STARS_TOOL_VAR} "${STARS_MINGW_${STARS_TOOL_VAR}}")
        endif()
    endif()
endforeach()

# Build tools run on the host; headers, libraries, and packages target Windows.
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
