class ServiceError(Exception):
    def __init__(self,code,message,status=400,**extra):
        self.status=status; self.body=dict(error=code,message=message,**extra)
