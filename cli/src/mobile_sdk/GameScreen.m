/* Native UIKit host for an opaque Carrot game and its reusable CPU surface. */
#import <UIKit/UIKit.h>
#import <QuartzCore/QuartzCore.h>
#import "sprout_game.h"
#include <stdlib.h>

@interface SproutView : UIView
- (void)setPlaying:(BOOL)value;
@end
@implementation SproutView {
    uintptr_t _game; uint32_t _w,_h; uint32_t *_pixels;
    CGContextRef _image; CADisplayLink *_clock; CFTimeInterval _last;
    NSMapTable<UITouch *,NSNumber *> *_ids; uint32_t _next; BOOL _running; CGRect _previousCourt;
}
- (instancetype)initWithFrame:(CGRect)frame {
    if((self=[super initWithFrame:frame])){
        self.backgroundColor=[UIColor colorWithRed:.043 green:.063 blue:.059 alpha:1];
        self.multipleTouchEnabled=YES; self.accessibilityLabel=@"Sprout game surface";
        _w=sprout_game_mobile_width();_h=sprout_game_mobile_height();
        if(sprout_game_mobile_abi()!=1||!_w||!_h||_w>2048||_h>2048)return nil;
        _game=sprout_game_mobile_open();if(!_game)return nil;
        _pixels=calloc((size_t)_w*_h,sizeof(*_pixels));if(!_pixels)return nil;
        CGColorSpaceRef rgb=CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
        _image=CGBitmapContextCreate(_pixels,_w,_h,8,(size_t)_w*4,rgb,kCGBitmapByteOrder32Little|kCGImageAlphaNoneSkipFirst);
        CGColorSpaceRelease(rgb);if(!_image)return nil;
        _ids=[NSMapTable strongToStrongObjectsMapTable];
    }
    return self;
}
- (CGRect)court {
    CGRect r=UIEdgeInsetsInsetRect(self.bounds,self.safeAreaInsets);
    CGFloat s=MAX(0,MIN(r.size.width/_w,r.size.height/_h));
    CGSize z=CGSizeMake(_w*s,_h*s);
    return CGRectMake(CGRectGetMidX(r)-z.width/2,CGRectGetMidY(r)-z.height/2,z.width,z.height);
}
- (void)setPlaying:(BOOL)value {
    [_clock invalidate];_clock=nil;_last=0;_running=value;[_ids removeAllObjects];
    if(_game)sprout_game_mobile_active(_game,value?1:0);
    if(value&&_game&&self.window){_clock=[CADisplayLink displayLinkWithTarget:self selector:@selector(frame:)];
        [_clock addToRunLoop:[NSRunLoop mainRunLoop] forMode:NSRunLoopCommonModes];}
}
- (void)didMoveToWindow{[super didMoveToWindow];[self setPlaying:self.window!=nil&&UIApplication.sharedApplication.applicationState==UIApplicationStateActive];}
- (void)safeAreaInsetsDidChange{[super safeAreaInsetsDidChange];[self setNeedsDisplay];}
- (void)layoutSubviews {
    [super layoutSubviews];CGRect now=[self court];
    if(_running&&!CGRectIsEmpty(_previousCourt)&&!CGRectEqualToRect(now,_previousCourt)){
        // A rotation or safe-area change invalidates all old contact positions.
        [self setPlaying:NO];[self setPlaying:YES];
    }
    _previousCourt=now;[self setNeedsDisplay];
}
- (void)frame:(CADisplayLink *)link {
    CFTimeInterval now=link.timestamp;uint32_t us=_last>0?(uint32_t)MIN(250000,MAX(0,(now-_last)*1000000)):0;_last=now;
    if(!_running||!sprout_game_mobile_frame(_game,us,_pixels,(size_t)_w*_h)){[self setPlaying:NO];return;}
    [self setNeedsDisplay];
}
- (void)drawRect:(CGRect)dirty {
    if(!_image)return;
    CGImageRef ref=CGBitmapContextCreateImage(_image);if(!ref)return;
    CGContextSetInterpolationQuality(UIGraphicsGetCurrentContext(),kCGInterpolationNone);
    [[UIImage imageWithCGImage:ref] drawInRect:[self court]];CGImageRelease(ref);
}
- (void)input:(NSSet<UITouch *> *)touches phase:(uint32_t)phase {
    if(!_running||!_game)return;CGRect court=[self court];if(CGRectIsEmpty(court))return;
    for(UITouch *touch in touches){
        CGPoint p=[touch locationInView:self];NSNumber *number=[_ids objectForKey:touch];
        if(phase==0){if(number||_ids.count>=8||!CGRectContainsPoint(court,p))continue;
            number=@(++_next);[_ids setObject:number forKey:touch];}
        else if(!number)continue;
        int x=(int)MAX(0,MIN(_w-1,(p.x-court.origin.x)*_w/court.size.width));
        int y=(int)MAX(0,MIN(_h-1,(p.y-court.origin.y)*_h/court.size.height));
        sprout_game_mobile_touch(_game,phase,number.unsignedIntValue,x,y);if(phase>=2)[_ids removeObjectForKey:touch];
    }
}
- (void)touchesBegan:(NSSet<UITouch *> *)t withEvent:(UIEvent *)e{[self input:t phase:0];}
- (void)touchesMoved:(NSSet<UITouch *> *)t withEvent:(UIEvent *)e{[self input:t phase:1];}
- (void)touchesEnded:(NSSet<UITouch *> *)t withEvent:(UIEvent *)e{[self input:t phase:2];}
- (void)touchesCancelled:(NSSet<UITouch *> *)t withEvent:(UIEvent *)e{[self input:t phase:3];}
- (void)dealloc{[_clock invalidate];if(_image)CGContextRelease(_image);free(_pixels);if(_game)sprout_game_mobile_close(_game);}
@end
@interface SproutDelegate : UIResponder <UIApplicationDelegate>
@property(nonatomic,strong) UIWindow *window;
@property(nonatomic,strong) SproutView *game;
@end
@implementation SproutDelegate
- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)options {
    self.window=[[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    UIViewController *vc=[UIViewController new];self.game=[[SproutView alloc] initWithFrame:self.window.bounds];
    if(self.game)vc.view=self.game;
    else{UILabel *problem=[UILabel new];problem.text=@"Unable to open this Sprout game's native surface.";vc.view=problem;}
    self.window.rootViewController=vc;[self.window makeKeyAndVisible];return YES;
}
- (void)applicationDidBecomeActive:(UIApplication *)app{[self.game setPlaying:YES];}
- (void)applicationWillResignActive:(UIApplication *)app{[self.game setPlaying:NO];}
- (void)applicationWillTerminate:(UIApplication *)app{[self.game setPlaying:NO];}
@end
int main(int argc,char **argv){@autoreleasepool{return UIApplicationMain(argc,argv,nil,NSStringFromClass(SproutDelegate.class));}}
