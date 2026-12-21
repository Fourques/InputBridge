// SPDX-License-Identifier: MIT
#pragma once

#include <string_view>

namespace inputbridge {
// encode_invite() serializes a JSON object as URL-safe base64. Check the
// entire payload so an alternate HTML representation cannot relay the invite.
inline bool containsInvite(std::string_view payload)
{
    return payload.find("inputbridge://ey") != std::string_view::npos;
}
} // namespace inputbridge
