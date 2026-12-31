"""Expand supplied continuous sessions. No calendar downloads or holiday guesses."""
def grid(sessions, seconds=60):
    sessions=tuple(sessions)
    if not sessions:
        return ()
    if seconds is not None and (type(seconds)!=int or seconds<=0):
        raise ValueError('周期必须为正整数')
    previous=None
    result=[]
    for start,end in sessions:
        if (type(start)!=int or type(end)!=int or start>=end or
                (previous is not None and start<previous)):
            raise ValueError('交易时段错误')
        previous=end
        if seconds is not None:
            if (end-start)%seconds:
                raise ValueError('时段不能被当前周期整除')
            result.extend((t,t+seconds) for t in range(start,end,seconds))
    if seconds is None:  # caller supplies one trading day only
        return ((sessions[0][0],sessions[-1][1]),)
    return tuple(result)
