#include "InviteGuard.h"
#include <cassert>
#include <string>

int main()
{
    using inputbridge::containsInvite;
    const std::string invitation = "inputbridge://eyJkZXZpY2UiOiB7fX0";
    assert(containsInvite(invitation));
    assert(containsInvite(std::string(12, '\0') + invitation));
    assert(containsInvite("<a href=\"" + invitation + "\">pair</a>"));
    assert(!containsInvite("https://example.com/image.png"));
    assert(!containsInvite("inputbridge://settings"));
    assert(!containsInvite("跨屏文字"));
    assert(!containsInvite(""));
}
